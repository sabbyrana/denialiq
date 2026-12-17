import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import make_url

from app.database.connection import Base, DATABASE_URL

# Explicitly register every existing DenialIQ model.
from app.models.claim import Claim
from app.models.document_extraction import DocumentExtraction
from app.models.document_claim_link import DocumentClaimLink
from app.models.evidence_validation import EvidenceValidation
from app.models.investigation import Investigation
from app.models.resolution import ResolutionPlan
from app.models.appeal import Appeal, AppealEvidence, AppealStatusHistory
from app.models.claim_audit import ClaimStatusHistory, ClaimAuditEvent
from app.models.organization import Organization
from app.models.user import User
from app.models.organization_invitation import OrganizationInvitation

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Allow migration tests to target a separate database copy.
database_url = os.environ.get(
    "DENIALIQ_DATABASE_URL",
    DATABASE_URL,
)

# Escape percent characters for ConfigParser.
config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%"),
)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    dialect_name = make_url(url).get_backend_name()

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=(dialect_name == "sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    configuration = config.get_section(
        config.config_ini_section,
        {},
    )

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=(
                connection.dialect.name == "sqlite"
            ),
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()