"""Initial Phase 2 identity and application configuration schema."""
# ruff: noqa: E501

from alembic import op

revision = "0001_identity"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE financial_years (
        id UUID NOT NULL, 
        label VARCHAR(16) NOT NULL, 
        starts_at DATE NOT NULL, 
        ends_at DATE NOT NULL, 
        enabled BOOLEAN DEFAULT 'true' NOT NULL, 
        position INTEGER DEFAULT '0' NOT NULL, 
        CONSTRAINT pk_financial_years PRIMARY KEY (id), 
        CONSTRAINT uq_financial_years_label UNIQUE (label)
    )
    """)
    op.execute("""
    CREATE TABLE permissions (
        id UUID NOT NULL, 
        code VARCHAR(96) NOT NULL, 
        description TEXT NOT NULL, 
        CONSTRAINT pk_permissions PRIMARY KEY (id), 
        CONSTRAINT uq_permissions_code UNIQUE (code)
    )
    """)
    op.execute("""
    CREATE TABLE policy_documents (
        id UUID NOT NULL, 
        code VARCHAR(48) NOT NULL, 
        version VARCHAR(32) NOT NULL, 
        title VARCHAR(180) NOT NULL, 
        body TEXT NOT NULL, 
        status VARCHAR(16) DEFAULT 'draft' NOT NULL, 
        is_current BOOLEAN DEFAULT 'false' NOT NULL, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_policy_documents PRIMARY KEY (id), 
        CONSTRAINT uq_policy_documents_code_version UNIQUE (code, version)
    )
    """)
    op.execute("""
    CREATE TABLE roles (
        id UUID NOT NULL, 
        code VARCHAR(48) NOT NULL, 
        name VARCHAR(80) NOT NULL, 
        description TEXT NOT NULL, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_roles PRIMARY KEY (id), 
        CONSTRAINT uq_roles_code UNIQUE (code), 
        CONSTRAINT uq_roles_name UNIQUE (name)
    )
    """)
    op.execute("""
    CREATE TABLE users (
        id UUID NOT NULL, 
        email VARCHAR(320) NOT NULL, 
        display_name VARCHAR(160) NOT NULL, 
        department VARCHAR(160), 
        status VARCHAR(16) DEFAULT 'active' NOT NULL, 
        auth_source VARCHAR(16) DEFAULT 'local' NOT NULL, 
        password_hash VARCHAR(512), 
        password_history JSON NOT NULL, 
        password_changed_at TIMESTAMP WITH TIME ZONE, 
        must_change_password BOOLEAN DEFAULT 'false' NOT NULL, 
        failed_login_count INTEGER DEFAULT '0' NOT NULL, 
        locked_until TIMESTAMP WITH TIME ZONE, 
        last_login_at TIMESTAMP WITH TIME ZONE, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_users PRIMARY KEY (id), 
        CONSTRAINT ck_users_status CHECK (status IN ('active', 'disabled', 'locked', 'pending'))
    )
    """)
    op.execute("""
    CREATE TABLE audit_events (
        id UUID NOT NULL, 
        actor_user_id UUID, 
        target_user_id UUID, 
        event_code VARCHAR(80) NOT NULL, 
        outcome VARCHAR(24) NOT NULL, 
        correlation_id VARCHAR(64), 
        details JSON NOT NULL, 
        ip_address VARCHAR(64), 
        user_agent VARCHAR(512), 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_audit_events PRIMARY KEY (id), 
        CONSTRAINT fk_audit_events_actor_user_id_users FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE SET NULL, 
        CONSTRAINT fk_audit_events_target_user_id_users FOREIGN KEY(target_user_id) REFERENCES users (id) ON DELETE SET NULL
    )
    """)
    op.execute("""
    CREATE TABLE notification_preferences (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        category VARCHAR(32) NOT NULL, 
        in_app_enabled BOOLEAN DEFAULT 'true' NOT NULL, 
        email_enabled BOOLEAN DEFAULT 'false' NOT NULL, 
        digest_frequency VARCHAR(24) DEFAULT 'immediately' NOT NULL, 
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_notification_preferences PRIMARY KEY (id), 
        CONSTRAINT uq_notification_preferences_user_category UNIQUE (user_id, category), 
        CONSTRAINT fk_notification_preferences_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE notifications (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        category VARCHAR(32) NOT NULL, 
        title VARCHAR(180) NOT NULL, 
        body TEXT NOT NULL, 
        route VARCHAR(300), 
        read_at TIMESTAMP WITH TIME ZONE, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_notifications PRIMARY KEY (id), 
        CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE reporting_periods (
        id UUID NOT NULL, 
        financial_year_id UUID NOT NULL, 
        code VARCHAR(16) NOT NULL, 
        label VARCHAR(64) NOT NULL, 
        starts_at DATE NOT NULL, 
        ends_at DATE NOT NULL, 
        position INTEGER DEFAULT '0' NOT NULL, 
        CONSTRAINT pk_reporting_periods PRIMARY KEY (id), 
        CONSTRAINT uq_reporting_periods_year_code UNIQUE (financial_year_id, code), 
        CONSTRAINT fk_reporting_periods_financial_year_id_financial_years FOREIGN KEY(financial_year_id) REFERENCES financial_years (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE role_permissions (
        role_id UUID NOT NULL, 
        permission_id UUID NOT NULL, 
        CONSTRAINT pk_role_permissions PRIMARY KEY (role_id, permission_id), 
        CONSTRAINT fk_role_permissions_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
        CONSTRAINT fk_role_permissions_permission_id_permissions FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE user_favourites (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        resource_key VARCHAR(160) NOT NULL, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_favourites PRIMARY KEY (id), 
        CONSTRAINT uq_user_favourites_user_resource UNIQUE (user_id, resource_key), 
        CONSTRAINT fk_user_favourites_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE user_identities (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        provider VARCHAR(160) NOT NULL, 
        subject VARCHAR(255) NOT NULL, 
        email VARCHAR(320), 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_identities PRIMARY KEY (id), 
        CONSTRAINT uq_user_identities_provider_subject UNIQUE (provider, subject), 
        CONSTRAINT fk_user_identities_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE user_mfa_methods (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        method VARCHAR(24) DEFAULT 'totp' NOT NULL, 
        secret_encrypted TEXT NOT NULL, 
        verified_at TIMESTAMP WITH TIME ZONE, 
        failed_attempts INTEGER DEFAULT '0' NOT NULL, 
        locked_until TIMESTAMP WITH TIME ZONE, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_mfa_methods PRIMARY KEY (id), 
        CONSTRAINT uq_user_mfa_methods_user_method UNIQUE (user_id, method), 
        CONSTRAINT fk_user_mfa_methods_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE user_recent_items (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        resource_key VARCHAR(160) NOT NULL, 
        last_accessed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_recent_items PRIMARY KEY (id), 
        CONSTRAINT uq_user_recent_user_resource UNIQUE (user_id, resource_key), 
        CONSTRAINT fk_user_recent_items_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE user_recovery_codes (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        code_hash VARCHAR(512) NOT NULL, 
        used_at TIMESTAMP WITH TIME ZONE, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_recovery_codes PRIMARY KEY (id), 
        CONSTRAINT fk_user_recovery_codes_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE user_roles (
        user_id UUID NOT NULL, 
        role_id UUID NOT NULL, 
        assigned_by UUID, 
        assigned_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role_id), 
        CONSTRAINT fk_user_roles_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
        CONSTRAINT fk_user_roles_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
        CONSTRAINT fk_user_roles_assigned_by_users FOREIGN KEY(assigned_by) REFERENCES users (id) ON DELETE SET NULL
    )
    """)
    op.execute("""
    CREATE TABLE user_sessions (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        token_hash VARCHAR(64) NOT NULL, 
        csrf_token_hash VARCHAR(64) NOT NULL, 
        active_role_id UUID, 
        auth_method VARCHAR(16) NOT NULL, 
        mfa_verified BOOLEAN DEFAULT 'false' NOT NULL, 
        remember_device BOOLEAN DEFAULT 'false' NOT NULL, 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        idle_expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
        absolute_expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
        revoked_at TIMESTAMP WITH TIME ZONE, 
        ip_address VARCHAR(64), 
        user_agent VARCHAR(512), 
        CONSTRAINT pk_user_sessions PRIMARY KEY (id), 
        CONSTRAINT fk_user_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
        CONSTRAINT uq_user_sessions_token_hash UNIQUE (token_hash), 
        CONSTRAINT fk_user_sessions_active_role_id_roles FOREIGN KEY(active_role_id) REFERENCES roles (id) ON DELETE SET NULL
    )
    """)
    op.execute("""
    CREATE TABLE user_trusted_devices (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        token_hash VARCHAR(64) NOT NULL, 
        user_agent VARCHAR(512), 
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
        revoked_at TIMESTAMP WITH TIME ZONE, 
        CONSTRAINT pk_user_trusted_devices PRIMARY KEY (id), 
        CONSTRAINT fk_user_trusted_devices_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
        CONSTRAINT uq_user_trusted_devices_token_hash UNIQUE (token_hash)
    )
    """)
    op.execute("""
    CREATE TABLE user_acknowledgements (
        id UUID NOT NULL, 
        user_id UUID NOT NULL, 
        policy_document_id UUID NOT NULL, 
        accepted_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        ip_address VARCHAR(64), 
        user_agent VARCHAR(512), 
        audit_event_id UUID, 
        CONSTRAINT pk_user_acknowledgements PRIMARY KEY (id), 
        CONSTRAINT uq_user_ack_user_policy UNIQUE (user_id, policy_document_id), 
        CONSTRAINT fk_user_acknowledgements_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
        CONSTRAINT fk_user_acknowledgements_policy_document_id_policy_documents FOREIGN KEY(policy_document_id) REFERENCES policy_documents (id) ON DELETE RESTRICT, 
        CONSTRAINT fk_user_acknowledgements_audit_event_id_audit_events FOREIGN KEY(audit_event_id) REFERENCES audit_events (id) ON DELETE SET NULL
    )
    """)
    op.execute("""
    CREATE TABLE user_preferences (
        user_id UUID NOT NULL, 
        theme VARCHAR(20) DEFAULT 'system' NOT NULL, 
        text_size INTEGER DEFAULT '100' NOT NULL, 
        number_format VARCHAR(20) DEFAULT 'en-ZA' NOT NULL, 
        date_format VARCHAR(20) DEFAULT 'yyyy-MM-dd' NOT NULL, 
        language VARCHAR(12) DEFAULT 'en-ZA' NOT NULL, 
        reduced_motion BOOLEAN DEFAULT 'false' NOT NULL, 
        colour_blind_safe BOOLEAN DEFAULT 'false' NOT NULL, 
        default_landing_page VARCHAR(160) DEFAULT '/' NOT NULL, 
        reporting_year_id UUID, 
        reporting_period_id UUID, 
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
        CONSTRAINT pk_user_preferences PRIMARY KEY (user_id), 
        CONSTRAINT ck_user_preferences_theme CHECK (theme IN ('light', 'dark', 'high-contrast', 'system')), 
        CONSTRAINT ck_user_preferences_text_size CHECK (text_size IN (100, 125, 150)), 
        CONSTRAINT fk_user_preferences_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
        CONSTRAINT fk_user_preferences_reporting_year_id_financial_years FOREIGN KEY(reporting_year_id) REFERENCES financial_years (id) ON DELETE SET NULL, 
        CONSTRAINT fk_user_preferences_reporting_period_id_reporting_periods FOREIGN KEY(reporting_period_id) REFERENCES reporting_periods (id) ON DELETE SET NULL
    )
    """)
    op.execute("""
    CREATE INDEX ix_policy_documents_current ON policy_documents (code, is_current)
    """)
    op.execute("""
    CREATE UNIQUE INDEX ix_users_email ON users (email)
    """)
    op.execute("""
    CREATE INDEX ix_users_status ON users (status)
    """)
    op.execute("""
    CREATE INDEX ix_audit_events_actor_created ON audit_events (actor_user_id, created_at)
    """)
    op.execute("""
    CREATE INDEX ix_audit_events_created ON audit_events (created_at)
    """)
    op.execute("""
    CREATE INDEX ix_notifications_user_read_created ON notifications (user_id, read_at, created_at)
    """)
    op.execute("""
    CREATE INDEX ix_user_recovery_codes_user_used ON user_recovery_codes (user_id, used_at)
    """)
    op.execute("""
    CREATE INDEX ix_user_sessions_user_active ON user_sessions (user_id, revoked_at, idle_expires_at)
    """)
    op.execute("""
    CREATE INDEX ix_user_trusted_devices_user_expiry ON user_trusted_devices (user_id, expires_at)
    """)


def downgrade() -> None:
    op.drop_table("user_preferences")
    op.drop_table("user_acknowledgements")
    op.drop_table("user_trusted_devices")
    op.drop_table("user_sessions")
    op.drop_table("user_roles")
    op.drop_table("user_recovery_codes")
    op.drop_table("user_recent_items")
    op.drop_table("user_mfa_methods")
    op.drop_table("user_identities")
    op.drop_table("user_favourites")
    op.drop_table("role_permissions")
    op.drop_table("reporting_periods")
    op.drop_table("notifications")
    op.drop_table("notification_preferences")
    op.drop_table("audit_events")
    op.drop_table("users")
    op.drop_table("roles")
    op.drop_table("policy_documents")
    op.drop_table("permissions")
    op.drop_table("financial_years")
