# Integration management

The source registry stores a source name, type, owner, method, optional secret reference and synthetic marker. It never stores a credential value or returns the secret-reference contents. Source registration is limited to administrators.

No connector has been provided in this repository for a named external CHIETA system. A connection test and sync request are persisted as `unavailable`; synchronisation is rejected until a real connector, approved technical specification and backend secret-management arrangement exist. A registry row is not presented as an active integration. Administrators may update owner, description and enablement metadata; enabling a row does not activate a connector.
