import hashlib
import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from pydantic import ValidationError

from app.models.identity import User
from app.modules.catalogue.models import Dataset, DatasetAuthorisation, DatasetVersion
from app.modules.catalogue.router import (
    _mapping_type_errors,
    _validate_draft_payload,
    list_dataset_owners,
)
from app.modules.catalogue.schemas import MappingTemplateFieldCreate, UploadDraftUpdate
from app.modules.catalogue.services.file_validation_service import (
    FileValidationError,
    validate_upload_file,
)
from app.modules.catalogue.services.malware_scan_service import MalwareScanner
from app.modules.catalogue.services.mapping_service import (
    APP_MAPPING_FIELDS,
    suggest_mappings,
    validate_mappings,
)
from app.modules.catalogue.services.profiling_service import profile_file
from app.modules.catalogue.services.storage_service import LocalStorageService, StorageError
from app.modules.catalogue.services.workbook_service import discover_worksheets


def test_version_history_includes_uploader_and_authorisation_without_crashing(monkeypatch) -> None:
    from app.modules.catalogue import router

    dataset = Dataset(id=uuid4())
    uploader = User(id=uuid4(), display_name="Synthetic Uploader")
    current = DatasetVersion(
        id=uuid4(), dataset_id=dataset.id, version_number=2, uploader_id=uploader.id
    )
    previous = DatasetVersion(id=uuid4(), dataset_id=dataset.id, version_number=1)
    authorisation = DatasetAuthorisation(status="approved")
    db = MagicMock()
    db.get.return_value = dataset
    db.execute.return_value.all.return_value = [
        (current, uploader, authorisation),
        (previous, None, None),
    ]
    monkeypatch.setattr(router, "_permission_to_view_dataset", lambda *_: True)

    result = router.get_dataset_versions(dataset.id, SimpleNamespace(), db)

    assert [item["version_number"] for item in result] == [2, 1]
    assert result[0]["uploaded_by"] == "Synthetic Uploader"
    assert result[0]["authorisation_status"] == "approved"
    assert result[1]["uploaded_by"] is None
    assert result[1]["authorisation_status"] is None


def test_dataset_owners_serializes_user_ids_as_strings() -> None:
    user_id = uuid4()
    user = User(id=user_id, display_name="Synthetic Data Owner", email="owner@example.test")
    db = MagicMock()
    db.scalars.return_value.all.return_value = [user]
    actor = SimpleNamespace(permissions=["datasets:upload"])

    assert list_dataset_owners(actor, db) == [
        {
            "id": str(user_id),
            "display_name": "Synthetic Data Owner",
            "email": "owner@example.test",
        }
    ]


def test_csv_profile_suppresses_sensitive_values_and_streams_aggregates(tmp_path: Path) -> None:
    path = tmp_path / "synthetic_people.csv"
    path.write_text(
        "ID Number,Age,Status\n1234567890123,30,Open\n9876543210987,40,Closed\n",
        encoding="utf-8",
    )

    result = profile_file(path, "csv", path.name, [0])
    columns = result["sheets"][0]["columns"]
    identity_column, age_column, _ = columns

    assert identity_column["sensitivity"] == "unclassified"
    assert identity_column["sensitivity_suggestions"]
    assert identity_column["minimum_value"] is None
    assert identity_column["numeric_mean"] is None
    assert age_column["numeric_mean"] == 35
    assert age_column["numeric_median"] == 35
    assert result["record_count"] == 2
    assert "1234567890123" not in repr(result)


def test_xlsx_discovery_and_profile_records_formula_and_error_cells(tmp_path: Path) -> None:
    path = tmp_path / "synthetic_app.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Synthetic Q2"
    sheet.append(["Indicator", "Target", "Actual"])
    sheet.append(["Learners", 10, "=1+2"])
    sheet.append(["Providers", 20, "#N/A"])
    hidden = workbook.create_sheet("Synthetic notes")
    hidden.sheet_state = "hidden"
    hidden.append(["Note"])
    workbook.save(path)

    inventory = discover_worksheets(path, "xlsx", path.name)
    result = profile_file(path, "xlsx", path.name, [0])

    assert len(inventory) == 2
    assert inventory[1]["hidden"] is True
    assert inventory[0]["formula_count"] == 1
    assert result["sheets"][0]["excel_error_count"] == 1
    assert result["sheets"][0]["columns"][2]["formula_count"] == 1
    assert result["structural_status"] == "passed_with_warnings"


def test_csv_profile_handles_new_columns_and_ignores_wider_preamble(tmp_path: Path) -> None:
    path = tmp_path / "synthetic_ragged.csv"
    path.write_text(
        "Synthetic,test,preamble,only\nCategory,Amount\nFirst,10\nSecond,20,30\nThird\n",
        encoding="utf-8",
    )

    result = profile_file(path, "csv", path.name, [0], {0: 2})
    sheet = result["sheets"][0]
    assert sheet["record_count"] == 3
    assert sheet["column_count"] == 3
    amount, extra = sheet["columns"][1:]
    assert amount["missing_values"] == 1
    assert amount["numeric_mean"] == 15
    assert extra["original_name"] == "Column 3"
    assert extra["missing_values"] == 2
    assert extra["missing_percent"] == 66.67
    assert extra["numeric_median"] == 30


def test_xlsx_discovery_preserves_row_numbers_after_blank_preamble(tmp_path: Path) -> None:
    path = tmp_path / "synthetic_blank_preamble.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Synthetic workbook"])
    worksheet.append([])
    worksheet.append([])
    worksheet.append(["Category", "Amount"])
    worksheet.append(["First", 25])
    workbook.save(path)

    sheet = discover_worksheets(path, "xlsx", path.name)[0]
    assert sheet["header_row"] == 4
    assert sheet["row_count"] == 5
    assert sheet["header_row"] <= sheet["row_count"]
    profile = profile_file(path, "xlsx", path.name, [0], {0: sheet["header_row"]})
    assert profile["record_count"] == 1


def test_csv_validation_handles_utf8_across_chunks_and_checks_the_entire_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "synthetic_utf8.csv"
    prefix = b"Notes\n" + b"a" * (16_383 - len(b"Notes\n"))
    path.write_bytes(prefix + "é\n".encode())
    assert validate_upload_file(path, path.name, 32_768) == "csv"

    for suffix, error_code in (
        (b"\n\xff", "CSV_ENCODING_UNSUPPORTED"),
        (b"\n\x00", "FILE_CONTENT_INVALID"),
        (b"\n\xc3", "CSV_ENCODING_UNSUPPORTED"),
    ):
        path.write_bytes(prefix + b"abc" + suffix)
        with pytest.raises(FileValidationError) as caught:
            validate_upload_file(path, path.name, 32_768)
        assert caught.value.code == error_code


def test_xlsx_validator_rejects_non_workbook_and_unsupported_extension(tmp_path: Path) -> None:
    csv_path = tmp_path / "fake.csv"
    csv_path.write_bytes(b"not,a workbook\x00")
    with pytest.raises(FileValidationError, match="supported CSV"):
        validate_upload_file(csv_path, csv_path.name, 1024)

    unsupported = tmp_path / "source.xlsm"
    unsupported.write_bytes(b"PK\x03\x04example")
    with pytest.raises(FileValidationError, match="Only .xlsx and .csv"):
        validate_upload_file(unsupported, unsupported.name, 1024)


def test_mapping_suggestions_require_confirmation_and_validate_required_fields() -> None:
    columns = [
        {"original_name": "Financial Year"},
        {"original_name": "Actual Value"},
        {"original_name": "Additional notes"},
    ]
    suggestions = suggest_mappings(columns, list(APP_MAPPING_FIELDS))

    assert suggestions[0]["canonical_field"] == "financial_year"
    assert suggestions[0]["user_confirmation_required"] is True
    assert suggestions[2]["canonical_field"] is None
    errors = validate_mappings(
        {"0:1": "financial_year"},
        {"0:1", "0:2"},
        list(APP_MAPPING_FIELDS),
    )
    assert errors == ["Map all required template fields before submitting the dataset."]

    # Reporting context is already selected in the upload form, so it need not
    # also be mapped from workbook columns.
    app_required_fields = {
        "indicator_id",
        "indicator_name",
        "annual_target",
        "period_target",
        "period_actual",
    }
    app_mappings = {f"0:{index}": field for index, field in enumerate(app_required_fields)}
    errors = validate_mappings(
        app_mappings,
        set(app_mappings),
        list(APP_MAPPING_FIELDS),
        satisfied_required_fields={"financial_year", "reporting_period"},
    )
    assert errors == []


def test_app_mapping_suggests_wide_dashboard_indicator_headers() -> None:
    columns = [
        {"original_name": "Performance Indicator"},
        {"original_name": "Column 2"},
        {"original_name": "2026/27"},
        {"original_name": "Q1 Target"},
        {"original_name": "Q2 Target"},
        {"original_name": "Q1 Actual"},
        {"original_name": "Q2 Actual"},
    ]
    suggestions = suggest_mappings(columns, list(APP_MAPPING_FIELDS))

    assert [item["canonical_field"] for item in suggestions] == [
        "indicator_id",
        "indicator_name",
        "annual_target",
        "period_target",
        "period_target",
        "period_actual",
        "period_actual",
    ]


def test_wide_period_mappings_and_dashboard_summary_are_accepted() -> None:
    fields = [
        {"canonical_field": "indicator_id", "required": True},
        {"canonical_field": "indicator_name", "required": True},
        {"canonical_field": "annual_target", "required": True},
        {"canonical_field": "period_target", "required": True},
        {"canonical_field": "period_actual", "required": True},
        {"canonical_field": "programme", "required": False},
    ]
    groups = {
        "0:1": "Dashboard",
        "0:2": "Dashboard",
        "0:3": "Dashboard",
        "0:4": "Dashboard",
        "1:1": "Programme 2",
        "1:2": "Programme 2",
        "1:3": "Programme 2",
        "1:4": "Programme 2",
        "1:5": "Programme 2",
        "1:6": "Programme 2",
        "1:7": "Programme 2",
    }
    mappings = {
        "0:1": "programme",
        "0:2": "programme",
        "0:3": "period_target",
        "0:4": "period_actual",
        "1:1": "indicator_id",
        "1:2": "indicator_name",
        "1:3": "annual_target",
        "1:4": "period_target",
        "1:5": "period_target",
        "1:6": "period_actual",
        "1:7": "period_actual",
    }

    assert (
        validate_mappings(
            mappings,
            set(groups),
            fields,
            source_groups=groups,
            summary_groups={"Dashboard"},
        )
        == []
    )


def test_dashboard_profiler_ignores_target_label_subheaders(tmp_path: Path) -> None:
    path = tmp_path / "wide_dashboard.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Programme 2"
    for column, value in enumerate(
        ["Performance Indicator", None, "2026/27", "Q2 Target", "Q2 Actual"], 1
    ):
        sheet.cell(4, column, value)
    sheet.cell(5, 3, "Annual Target")
    for column, value in enumerate(["2.1", "Synthetic indicator", 10, 2, 1], 1):
        sheet.cell(6, column, value)
    workbook.save(path)
    workbook.close()

    profile = profile_file(path, "xlsx", path.name, [0], {0: 4})
    columns = profile["sheets"][0]["columns"]

    assert profile["record_count"] == 1
    assert columns[2]["original_name"] == "2026/27"
    assert columns[2]["inferred_type"] == "integer"


def test_mapping_validation_allows_same_canonical_fields_on_separate_worksheets() -> None:
    fields = [
        {"canonical_field": "indicator_id", "required": True},
        {"canonical_field": "indicator_name", "required": True},
    ]
    source_groups = {
        "0:1": "Programme 1",
        "0:2": "Programme 1",
        "1:1": "Programme 2",
        "1:2": "Programme 2",
    }
    mappings = {
        "0:1": "indicator_id",
        "0:2": "indicator_name",
        "1:1": "indicator_id",
        "1:2": "indicator_name",
    }

    assert (
        validate_mappings(
            mappings,
            set(source_groups),
            fields,
            source_groups=source_groups,
        )
        == []
    )

    mappings["0:2"] = "indicator_id"
    assert validate_mappings(
        mappings,
        set(source_groups),
        fields,
        source_groups=source_groups,
    ) == [
        "A canonical field can be mapped only once per selected worksheet. "
        "Duplicates: Programme 1: indicator_id.",
        "Map all required template fields before submitting the dataset.",
    ]


def test_local_storage_rejects_traversal_and_keeps_objects_under_private_root(
    tmp_path: Path,
) -> None:
    storage = LocalStorageService(tmp_path / "private")
    source = tmp_path / "source.csv"
    source.write_text("synthetic", encoding="utf-8")

    storage.store_path(source, "quarantine/upload/file.csv")
    with storage.open("quarantine/upload/file.csv") as stored:
        assert stored.read() == b"synthetic"
    with pytest.raises(StorageError):
        storage.open("../outside.csv")
    assert storage.exists("quarantine/upload/file.csv")


def test_local_storage_handles_long_upload_keys_on_windows(tmp_path: Path) -> None:
    storage = LocalStorageService(tmp_path / "private-storage")
    assert storage.health_status() == "available"
    digest = hashlib.sha256(b"synthetic workbook").hexdigest()
    key = f"uploads/{'a' * 36}/chunks/00000000/{digest}"

    storage.store(io.BytesIO(b"synthetic workbook"), key)

    assert storage.exists(key)


def test_missing_clamav_is_reported_as_unavailable_not_clean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.catalogue.services import malware_scan_service

    monkeypatch.setattr(
        malware_scan_service, "get_settings", lambda: type("Settings", (), {"clamav_host": None})()
    )
    result = MalwareScanner().scan(Path("not-opened-when-scanner-is-missing"))

    assert result.status == "unavailable"
    assert result.result == "scanner_not_configured"
    assert MalwareScanner().health_status() == "not_configured"


def test_draft_validation_rejects_server_owned_and_nested_fields() -> None:
    allowed = UploadDraftUpdate(
        current_step=2,
        draft_data={"overview": {"name": "Synthetic Q2 APP"}},
    )
    _validate_draft_payload(allowed)

    with pytest.raises(HTTPException) as captured:
        _validate_draft_payload(
            UploadDraftUpdate(current_step=2, draft_data={"profile": {"raw_rows": ["secret"]}})
        )
    assert captured.value.status_code == 422


def test_mapping_type_validation_blocks_text_for_numeric_targets() -> None:
    errors = _mapping_type_errors(
        [
            {
                "worksheet_index": 0,
                "columns": [{"position": 1, "inferred_type": "text"}],
            }
        ],
        {"0:1": "period_actual"},
        [{"canonical_field": "period_actual", "expected_type": "decimal"}],
    )
    assert errors == [
        "The source column mapped to period_actual has an incompatible inferred type."
    ]


def test_mapping_template_field_aliases_are_trimmed_and_validated() -> None:
    field = MappingTemplateFieldCreate(
        canonical_field="period_actual",
        aliases=[" Actual ", "Actual"],
        expected_type="decimal",
        required=True,
        position=1,
    )
    assert field.aliases == ["Actual"]

    with pytest.raises(ValidationError):
        MappingTemplateFieldCreate(
            canonical_field="period_actual",
            aliases=["x" * 241],
            position=1,
        )
