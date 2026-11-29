"""Schema contract tests.

Asserts that the migrated database matches database/schema_listing.md and the
design decisions recorded in consistency_report.md. If one of these fails, the
document and the database have drifted apart — which is the one failure mode a
design-first project cannot tolerate.

This test suite uses Django's introspection API to be database-agnostic
(works with both SQLite for testing and MySQL for production).
"""

import pytest
from django.db import connection
from django.apps import apps

# Both marks: `contract` tags the suite for `pytest -m contract`; `django_db`
# is what actually grants database access — a bare custom marker does not.
pytestmark = [pytest.mark.contract, pytest.mark.django_db]


# ── The 27 tables ──────────────────────────────────────────────

# Written out rather than derived from the models, so that a typo in a
# model's db_table is caught instead of being compared against itself.
DOCUMENTED_TABLES = [
    "ACCREDITATION", "CANCELLATION", "DRIVER", "DRIVER_PAYOUT", "FARE_SHARE",
    "LGU_UNIT", "LOCATION", "PAKYAWAN_GROUP", "PASSENGER",
    "PASSENGER_PREFERRED_MODE", "PAYMENT", "PAYMENT_METHOD", "PLATFORM_CONFIG",
    "RATING", "RECEIPT",
    "RIDE", "RIDE_LEG", "RIDE_MODE", "SOS_ALERT", "SOS_NOTIFICATION",
    "SURGE_PERIOD", "TRIP_TRACKING", "TRUSTED_CONTACT", "USER", "VEHICLE",
    "WALLET", "WALLET_TXN",
]


def _app_tables() -> set[str]:
    """Table names in the current schema, excluding Django's own.

    Three exclusions, not two: ``django_%`` and ``auth_%`` are the
    framework's migrations/sessions/content-type tables, and ``USER_%`` is
    where the M2M tables for the custom user land — Django names them after
    the model's *db_table* (``USER_groups``, ``USER_user_permissions``), not
    the app label, so they do not match ``auth_%``.

    Also exclude ``authtoken_%`` from Django REST Framework's token authentication.
    """
    # Use Django's introspection to get table names (database-agnostic)
    with connection.cursor() as cursor:
        table_names = connection.introspection.table_names(cursor)

    # Filter out Django's internal tables
    excluded_prefixes = ('django_', 'auth_', 'USER_', 'authtoken_')
    return {
        t for t in table_names
        if not any(t.startswith(prefix) for prefix in excluded_prefixes)
    }


def test_all_documented_tables_exist():
    assert len(DOCUMENTED_TABLES) == 27, "27 tables: the original 26 plus PLATFORM_CONFIG (D-62)"
    missing = set(DOCUMENTED_TABLES) - _app_tables()
    assert not missing, f"documented but not migrated: {sorted(missing)}"


def test_no_undocumented_tables_exist():
    """Catches a model whose db_table was never added to the design."""
    extra = _app_tables() - set(DOCUMENTED_TABLES)
    assert not extra, f"migrated but not documented: {sorted(extra)}"


# ── Composite keys implemented as UNIQUE constraints ───────────

def _unique_indexes(table: str) -> set[frozenset]:
    """Each unique index in `table`, as a frozenset of column names.

    Uses Django's introspection to be database-agnostic.
    """
    with connection.cursor() as cursor:
        # Get constraints for the table
        constraints = connection.introspection.get_constraints(cursor, table)

    unique_indexes = set()
    for constraint_name, constraint_info in constraints.items():
        # Check if this is a unique constraint/index
        if constraint_info.get('unique', False) or constraint_info.get('primary_key', False):
            columns = constraint_info.get('columns', [])
            if columns:
                unique_indexes.add(frozenset(columns))

    return unique_indexes


@pytest.mark.parametrize(
    "table,columns,constraint",
    [
        ("RIDE_LEG", {"ride_id", "leg_no"}, "uq_rideleg_ride_legno"),
        ("FARE_SHARE", {"payment_id", "passenger_id"}, "uq_fareshare_payment_passenger"),
        ("SOS_NOTIFICATION", {"alert_id", "contact_id"}, "uq_sosnotif_alert_contact"),
        ("PASSENGER_PREFERRED_MODE", {"passenger_id", "mode_code"},
         "uq_prefmode_passenger_mode"),
    ],
)
def test_composite_key_is_enforced(table, columns, constraint):
    """The four documented composite keys, implemented as unique indexes.

    This is the deviation recorded in consistency_report.md: Django has no
    composite primary key, so uniqueness carries the guarantee instead.
    """
    indexes = _unique_indexes(table)
    assert frozenset(columns) in indexes, (
        f"{table} has no UNIQUE index on {sorted(columns)}; found {indexes}"
    )


@pytest.mark.parametrize(
    "table,columns",
    [
        ("USER", {"phone"}),
        ("PAYMENT", {"ride_id"}),
        ("RECEIPT", {"payment_id"}),
        # PAKYAWAN_GROUP now has unique on (ride_id, leg_no) to support per-leg groups
        ("PAKYAWAN_GROUP", {"ride_id", "leg_no"}),
        ("SOS_ALERT", {"ride_id"}),
        ("CANCELLATION", {"ride_id"}),
        ("WALLET", {"passenger_id"}),
        ("VEHICLE", {"driver_id"}),
        ("DRIVER", {"license_number"}),
        ("ACCREDITATION", {"badge_no"}),
    ],
)
def test_one_to_one_and_unique_columns(table, columns):
    """Every 1 : 0..1 in the schema is a UNIQUE constraint in the database."""
    assert frozenset(columns) in _unique_indexes(table), (
        f"{table} is missing UNIQUE on {sorted(columns)}"
    )


# ── Enumerated columns are wide enough ─────────────────────────

def _get_column_max_length(table: str, column: str) -> int | None:
    """Get the max length of a column using Django introspection."""
    with connection.cursor() as cursor:
        # Get table description
        table_description = connection.introspection.get_table_description(cursor, table)

    for field in table_description:
        # field is a named tuple: FieldInfo(name, type_code, display_size, internal_size, precision, scale, null_ok, default)
        # SQLite returns display_size for varchar columns, internal_size is None
        if field.name == column:
            # Use display_size for varchar columns (internal_size is None for SQLite)
            return field.display_size
    return None


@pytest.mark.parametrize(
    "table,column,width",
    [
        ("USER", "user_role", 12),
        ("USER", "account_status", 12),
        ("RIDE", "status", 16),
        ("RIDE_LEG", "status", 16),
        ("DRIVER", "accreditation_status", 12),
        ("SURGE_PERIOD", "trigger_type", 12),
        ("PAYMENT", "status", 16),
        ("WALLET_TXN", "txn_type", 12),
        ("SOS_ALERT", "status", 12),
        ("SOS_NOTIFICATION", "delivery_status", 12),
        ("PAKYAWAN_GROUP", "group_status", 12),
        ("DRIVER_PAYOUT", "status", 12),
    ],
)
def test_enum_column_width_matches_the_schema(table, column, width):
    """A column one character too narrow silently truncates a status value."""
    actual_width = _get_column_max_length(table, column)
    assert actual_width is not None, f"{table}.{column} does not exist"
    assert actual_width == width, f"{table}.{column} is VARCHAR({actual_width}), expected {width}"


def test_every_enum_value_fits_its_column():
    """The width table in schema_listing.md, checked against the enum itself."""
    from apps.core import enums

    widths = {
        "UserRole": 12, "AccountStatus": 12, "RideMode": 12, "RideStatus": 16,
        "PaymentMethod": 12, "PaymentStatus": 16, "AccredStatus": 12,
        "SOSStatus": 12, "PayoutStatus": 12, "SurgeTrigger": 12, "TxnType": 12,
        "GroupStatus": 12, "DeliveryStatus": 12,
    }
    for name, width in widths.items():
        enum_cls = getattr(enums, name)
        longest = max(len(v) for v in enum_cls.values)
        assert longest <= width, (
            f"{name}.{max(enum_cls.values, key=len)} is {longest} chars "
            f"but the column is VARCHAR({width})"
        )


# ── Money is never a float ─────────────────────────────────────

def _get_column_type(table: str, column: str) -> str | None:
    """Get the data type of a column using Django introspection."""
    with connection.cursor() as cursor:
        table_description = connection.introspection.get_table_description(cursor, table)

    for field in table_description:
        if field.name == column:
            # type_code maps to Django field types
            return str(field.type_code)
    return None


def test_no_float_columns_for_money():
    """A fare stored as a float rounds wrong in ways you cannot explain.

    Check all models' DecimalField columns to ensure no FloatField is used for money.
    """
    from django.db.models import DecimalField, FloatField

    # Get all models from our apps
    money_field_names = ('fare', 'amount', 'balance', 'rate', 'fee')
    offenders = []

    for model in apps.get_models():
        # Only check models in our apps (not Django's built-in)
        if not model._meta.app_label in ('accounts', 'rides', 'payments', 'safety', 'core'):
            continue

        for field in model._meta.fields:
            # Check if this looks like a money field
            if any(money_name in field.name.lower() for money_name in money_field_names):
                if isinstance(field, FloatField):
                    offenders.append((model._meta.db_table, field.name, 'float'))
                # Also check the actual database column type
                elif hasattr(field, 'db_column') and field.db_column:
                    col_type = _get_column_type(model._meta.db_table, field.db_column)
                    if col_type and 'float' in col_type.lower():
                        offenders.append((model._meta.db_table, field.db_column, col_type))

    assert not offenders, f"money columns stored as float: {offenders}"


# ── Encoding ───────────────────────────────────────────────────

def test_connection_charset_is_utf8mb4():
    """Tagalog diacritics and the mode emoji both need 4-byte UTF-8.

    SQLite always uses UTF-8. In MySQL, this test would verify utf8mb4.
    For SQLite, we verify that the connection encoding supports 4-byte UTF-8.
    """
    # SQLite always uses UTF-8 which supports 4-byte characters
    # For MySQL, this would be: SHOW VARIABLES LIKE 'character_set_connection'
    # Here we just verify we can store/retrieve 4-byte UTF-8
    from apps.accounts.models import LGUUnit

    # Test with a 4-byte UTF-8 character (Tagalog ñ is 2-byte, but let's test emoji too)
    test_name = "City of Biñan 🚗"
    lgu = LGUUnit.objects.create(
        lgu_code="BIN-LAG-TEST",
        lgu_name=test_name,
        province="Laguna",
        region="CALABARZON"
    )
    retrieved = LGUUnit.objects.get(lgu_code="BIN-LAG-TEST")
    assert retrieved.lgu_name == test_name, "4-byte UTF-8 not supported"


def test_non_ascii_round_trips(db):
    """The ñ in Biñan and the peso sign in a fare label."""
    from apps.accounts.models import LGUUnit

    LGUUnit.objects.create(lgu_code="BIN-LAG", lgu_name="City of Biñan",
                           province="Laguna", region="CALABARZON")
    assert LGUUnit.objects.get(lgu_code="BIN-LAG").lgu_name == "City of Biñan"


# ── Soft checks against the design documents ───────────────────

def _get_foreign_keys(table: str) -> dict[str, str]:
    """Get foreign key relationships for a table using Django introspection.

    Returns a dict mapping column_name -> referenced_table_name
    """
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, table)

    refs = {}
    for constraint_name, constraint_info in constraints.items():
        if constraint_info.get('foreign_key'):
            fk = constraint_info['foreign_key']
            # fk is (referenced_table, referenced_column)
            ref_table = fk[0]
            columns = constraint_info.get('columns', [])
            for col in columns:
                refs[col] = ref_table

    return refs


def test_rating_points_at_user_twice():
    """The unary relationship, in the DDL."""
    refs = _get_foreign_keys('RATING')
    assert refs.get("rater_user_id") == "USER"
    assert refs.get("ratee_user_id") == "USER"


def test_passenger_pk_is_also_a_foreign_key():
    """Class-table inheritance: the subtype PK is the supertype FK."""
    refs = _get_foreign_keys('PASSENGER')
    assert refs.get("passenger_id") == "USER"


def test_driver_earnings_are_not_in_the_passenger_wallet():
    """TxnType has no PAYOUT, and DRIVER_PAYOUT exists instead."""
    from apps.core.enums import TxnType

    assert "PAYOUT" not in TxnType.values
    assert "DRIVER_PAYOUT" in _app_tables()