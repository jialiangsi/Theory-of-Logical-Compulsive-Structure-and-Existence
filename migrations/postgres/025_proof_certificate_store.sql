-- Immutable tenant-scoped content-addressed proof certificates.
CREATE TABLE lcse_proof_certificate (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    certificate_digest TEXT NOT NULL CHECK (
        length(certificate_digest) = 64 AND certificate_digest ~ '^[0-9a-f]{64}$'
    ),
    certificate_ref TEXT NOT NULL CHECK (certificate_ref = 'proof-cert:' || certificate_digest),
    proof_ref TEXT NOT NULL CHECK (length(btrim(proof_ref)) > 0),
    scope_digest TEXT NOT NULL CHECK (
        length(scope_digest) = 64 AND scope_digest ~ '^[0-9a-f]{64} CHECK (schema_version = 'lcse-proof-cert/1'),
    certificate_json JSONB NOT NULL CHECK (jsonb_typeof(certificate_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, certificate_digest),
    UNIQUE (tenant_id, certificate_ref),
    CHECK (certificate_json ->> 'certificate_digest' = certificate_digest),
    CHECK (certificate_json ->> 'certificate_ref' = certificate_ref),
    CHECK (certificate_json ->> 'proof_ref' = proof_ref),
    CHECK (certificate_json ->> 'scope_digest' = scope_digest),
    CHECK (certificate_json ->> 'rule_protocol_digest' = rule_protocol_digest),
    CHECK (certificate_json ->> 'schema_version' = schema_version),
    CHECK (octet_length(certificate_json::text) <= 16777216)
);

CREATE TABLE lcse_proof_certificate_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]{64}

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (
            length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]{64}
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
)
    )
);

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

        )
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
)
    )
);

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

    ),
    rule_protocol_digest TEXT NOT NULL CHECK (
        length(rule_protocol_digest) = 64 AND rule_protocol_digest ~ '^[0-9a-f]{64} CHECK (schema_version = 'lcse-proof-cert/1'),
    certificate_json JSONB NOT NULL CHECK (jsonb_typeof(certificate_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, certificate_digest),
    UNIQUE (tenant_id, certificate_ref),
    CHECK (certificate_json ->> 'certificate_digest' = certificate_digest),
    CHECK (certificate_json ->> 'certificate_ref' = certificate_ref),
    CHECK (certificate_json ->> 'proof_ref' = proof_ref),
    CHECK (certificate_json ->> 'scope_digest' = scope_digest),
    CHECK (certificate_json ->> 'schema_version' = schema_version),
    CHECK (octet_length(certificate_json::text) <= 16777216)
);

CREATE TABLE lcse_proof_certificate_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]{64}

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (
            length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]{64}
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
)
    )
);

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

        )
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
)
    )
);

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

    ),
    schema_version TEXT NOT NULL CHECK (schema_version = 'lcse-proof-cert/1'),
    certificate_json JSONB NOT NULL CHECK (jsonb_typeof(certificate_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, certificate_digest),
    UNIQUE (tenant_id, certificate_ref),
    CHECK (certificate_json ->> 'certificate_digest' = certificate_digest),
    CHECK (certificate_json ->> 'certificate_ref' = certificate_ref),
    CHECK (certificate_json ->> 'proof_ref' = proof_ref),
    CHECK (certificate_json ->> 'scope_digest' = scope_digest),
    CHECK (certificate_json ->> 'schema_version' = schema_version),
    CHECK (octet_length(certificate_json::text) <= 16777216)
);

CREATE TABLE lcse_proof_certificate_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]{64}

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (
            length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]{64}
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
)
    )
);

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

        )
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
)
    )
);

CREATE TABLE lcse_proof_certificate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    certificate_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'CERTIFICATE_STORED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]{64}$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, certificate_digest),
    FOREIGN KEY (tenant_id, certificate_digest)
        REFERENCES lcse_proof_certificate(tenant_id, certificate_digest) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_certificate_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_certificate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_CERTIFICATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_certificate_event_head_guard
BEFORE UPDATE ON lcse_proof_certificate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_certificate_event_head_update();

ALTER TABLE lcse_proof_certificate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_tenant_policy ON lcse_proof_certificate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_head_tenant_policy ON lcse_proof_certificate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_certificate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_certificate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_certificate_event_tenant_policy ON lcse_proof_certificate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
