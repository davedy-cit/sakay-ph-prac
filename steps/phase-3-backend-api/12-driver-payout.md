# Step 3.12 — Driver Payout

**Phase 3: Backend API — Day 22 of 22**  
**Status:** READY TO IMPLEMENT  
**Depends on:** Step 3.11 (Payment, Wallet and Receipt) — COMPLETE  
**Estimated effort:** 2–3 hours

---

## 1. Purpose

Implement the **driver payout** feature — the counterpart of passenger payment. When a driver completes rides, their earnings accumulate. The driver can request a payout to their GCash/Maya wallet, which is processed via the simulated gateway adapter.

Deliverables:
- `apps/payments/services.py` — Add `PayoutService` (extends `GatewayAdapter` for disbursement)
- `apps/payments/serializers.py` — Add `DriverPayoutSerializer`, `RequestPayoutSerializer`
- `apps/payments/views.py` — Add `DriverPayoutViewSet` (driver-scoped + admin actions)
- `apps/payments/urls.py` — URL routes for payout endpoints
- Tests covering payout request, simulated disbursement, status tracking

---

## 2. Design Context (from `database/schema_listing.md`)

### Table 19 — `DRIVER_PAYOUT`

| Column | Type | Key | References |
|--------|------|-----|------------|
| payout_id | UUID | PK | — |
| driver_id | UUID | NOT NULL, FK | DRIVER.driver_id |
| method_code | VARCHAR(12) | NOT NULL, FK | PAYMENT_METHOD.method_code |
| amount | DECIMAL(10,2) | NOT NULL, ≥ 0 | — |
| gateway_ref | VARCHAR(40) | — | — |
| status | VARCHAR(12) | NOT NULL | — |
| requested_at | DATETIME | NOT NULL | — |
| paid_at | DATETIME | NULL | — |

> **PayoutStatus:** `REQUESTED`, `PROCESSING`, `PAID`, `FAILED`  
> **Note:** This is for driver earnings — the counterpart of `PAYMENT` which collects from passengers. A payout cannot be a `WALLET_TXN` row because `WALLET` is passenger-scoped.

---

## 3. Model Already Exists

`DriverPayout` is defined in `apps/payments/models.py` (created in Phase 2, Step 2.06).

Key model methods already present:
- `DriverPayout.is_settled` — True if status == PAID

Admin registration already exists in `apps/payments/admin.py`.

---

## 4. API Endpoints

### 4.1 Driver-Facing

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/payments/payouts/request/` | Request payout (amount, method_code) |
| GET | `/api/payments/payouts/my/` | List current driver's payouts |
| GET | `/api/payments/payouts/{payout_id}/` | Get payout details |

### 4.2 Admin-Facing

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/payments/payouts/` | List all payouts (admin) |
| PATCH | `/api/payments/payouts/{payout_id}/process/` | Admin marks as PROCESSING |
| PATCH | `/api/payments/payouts/{payout_id}/complete/` | Admin marks as PAID (simulated disbursement) |
| PATCH | `/api/payments/payouts/{payout_id}/fail/` | Admin marks as FAILED |

---

## 5. Implementation Tasks

### 5.1 Extend `apps/payments/serializers.py`

```python
class DriverPayoutSerializer(serializers.ModelSerializer):
    method_name = serializers.CharField(source="method.method_name", read_only=True)
    driver_name = serializers.CharField(source="driver.user.full_name", read_only=True)

    class Meta:
        model = DriverPayout
        fields = [
            "id", "driver", "driver_name", "method", "method_name",
            "amount", "gateway_ref", "status", "requested_at", "paid_at",
        ]
        read_only_fields = fields


class RequestPayoutSerializer(serializers.Serializer):
    """Input for requesting a payout."""
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("1.00"))
    method_code = serializers.CharField(max_length=12)

    def validate_method_code(self, value):
        if not PaymentMethodLookup.objects.filter(method_code=value).exists():
            raise serializers.ValidationError("Invalid payment method")
        return value
```

### 5.2 Extend `apps/payments/services.py`

Add `PayoutService` class and extend `GatewayAdapter` for disbursement:

```python
class GatewayAdapter:
    # ... existing charge() and refund() methods ...

    @staticmethod
    def disburse(amount: Decimal, method_code: str, reference: str) -> dict:
        """
        Simulate a disbursement (payout) to driver's GCash/Maya.

        Args:
            amount: Amount to disburse
            method_code: GCASH or MAYA
            reference: Our internal reference (payout_id)

        Returns:
            Dict with 'success' (bool), 'gateway_ref' (str), 'error' (str or None)
        """
        gateway_ref = f"{SIMULATED_GATEWAY_PREFIX}{method_code}-PAYOUT-{reference[:8]}"

        # For demo: always succeed. In real integration, check response.
        return {"success": True, "gateway_ref": gateway_ref, "error": None}


class PayoutService:
    """Domain service for driver payout processing."""

    @staticmethod
    @transaction.atomic
    def request_payout(driver: Driver, amount: Decimal, method_code: str) -> DriverPayout:
        """
        Create a payout request.

        Validates driver has sufficient earnings (sum of completed rides - already paid out).
        """
        # Calculate available earnings
        available = PayoutService.get_available_earnings(driver)
        if amount > available:
            raise ValueError(f"Insufficient earnings: {available} < {amount}")

        payout = DriverPayout.objects.create(
            driver=driver,
            method=PaymentMethodLookup.objects.get(method_code=method_code),
            amount=amount,
            status=PayoutStatus.REQUESTED,
            requested_at=timezone.now(),
        )

        logger.info(f"Payout {payout.id} requested by driver {driver.id} for {amount}")
        return payout

    @staticmethod
    @transaction.atomic
    def process_payout(payout: DriverPayout) -> DriverPayout:
        """
        Simulate gateway disbursement.

        Called by admin (or automated job). Updates status to PROCESSING,
        calls gateway, then PAID or FAILED.
        """
        if payout.status != PayoutStatus.REQUESTED:
            raise ValueError("Only REQUESTED payouts can be processed")

        payout.status = PayoutStatus.PROCESSING
        payout.save(update_fields=["status"])

        # Call gateway
        gateway_result = GatewayAdapter.disburse(
            amount=payout.amount,
            method_code=payout.method.method_code,
            reference=str(payout.id)
        )

        if not gateway_result["success"]:
            payout.status = PayoutStatus.FAILED
            payout.gateway_ref = gateway_result["gateway_ref"]
            payout.save(update_fields=["status", "gateway_ref"])
            logger.warning(f"Payout {payout.id} failed: {gateway_result['error']}")
            return payout

        # Success
        payout.status = PayoutStatus.PAID
        payout.gateway_ref = gateway_result["gateway_ref"]
        payout.paid_at = timezone.now()
        payout.save(update_fields=["status", "gateway_ref", "paid_at"])

        logger.info(f"Payout {payout.id} completed for driver {payout.driver.id}")
        return payout

    @staticmethod
    def get_available_earnings(driver: Driver) -> Decimal:
        """
        Calculate driver's available earnings for payout.

        Sum of completed ride fares where driver was assigned, minus already paid out amounts.
        In a full implementation, this would use a commission rate from PLATFORM_CONFIG.
        """
        # For MVP: sum of completed ride fares where driver was the driver
        # minus sum of PAID payouts
        from apps.rides.models import Ride, RideStatus

        completed_rides = Ride.objects.filter(
            driver=driver,
            status=RideStatus.COMPLETED
        )
        total_fare = completed_rides.aggregate(
            total=models.Sum("fare_amount")
        )["total"] or Decimal("0.00")

        paid_out = DriverPayout.objects.filter(
            driver=driver,
            status=PayoutStatus.PAID
        ).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")

        # Apply platform commission (10% from PLATFORM_CONFIG)
        # For MVP, assume 10% commission
        commission_rate = Decimal("0.10")
        net_earnings = total_fare * (Decimal("1.00") - commission_rate)

        available = net_earnings - paid_out
        return max(available, Decimal("0.00"))

    @staticmethod
    def get_payout_history(driver: Driver) -> models.QuerySet:
        """Get driver's payout history."""
        return DriverPayout.objects.filter(driver=driver)
```

### 5.3 Extend `apps/payments/views.py`

```python
class IsDriver(permissions.BasePermission):
    """Permission: user must have a driver profile."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and hasattr(request.user, "driver_profile")


class DriverPayoutViewSet(viewsets.GenericViewSet):
    """
    ViewSet for driver payout operations.

    Driver endpoints:
    - POST /api/payments/payouts/request/ — Request payout
    - GET /api/payments/payouts/my/ — List my payouts
    - GET /api/payments/payouts/{id}/ — Get payout details

    Admin endpoints:
    - GET /api/payments/payouts/ — List all payouts
    - PATCH /api/payments/payouts/{id}/process/ — Process payout
    - PATCH /api/payments/payouts/{id}/complete/ — Mark as paid
    - PATCH /api/payments/payouts/{id}/fail/ — Mark as failed
    """
    serializer_class = DriverPayoutSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = DriverPayout.objects.select_related("driver__user", "method")

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "driver_profile"):
            return self.queryset.filter(driver__user_id=user.driver_profile.user_id)
        if user.is_staff:
            return self.queryset
        return self.queryset.none()

    @action(detail=False, methods=["post"])
    def request(self, request):
        """POST /api/payments/payouts/request/ — Request payout."""
        if not hasattr(request.user, "driver_profile"):
            raise PermissionDenied("Only drivers can request payouts")

        serializer = RequestPayoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        driver = request.user.driver_profile
        payout = PayoutService.request_payout(
            driver=driver,
            amount=serializer.validated_data["amount"],
            method_code=serializer.validated_data["method_code"],
        )

        output_serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def my(self, request):
        """GET /api/payments/payouts/my/ — List current driver's payouts."""
        return self.list(request)

    @action(detail=True, methods=["patch"])
    def process(self, request, pk=None):
        """PATCH /api/payments/payouts/{id}/process/ — Admin: process payout."""
        if not request.user.is_staff:
            raise PermissionDenied("Admin only")

        payout = self.get_object()
        payout = PayoutService.process_payout(payout)

        serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(serializer.data)

    @action(detail=True, methods=["patch"])
    def complete(self, request, pk=None):
        """PATCH /api/payments/payouts/{id}/complete/ — Admin: mark as paid."""
        if not request.user.is_staff:
            raise PermissionDenied("Admin only")

        payout = self.get_object()
        if payout.status != PayoutStatus.PROCESSING:
            return Response(
                {"detail": "Only PROCESSING payouts can be completed"},
                status=status.HTTP_400_BAD_REQUEST
            )

        payout.status = PayoutStatus.PAID
        payout.paid_at = timezone.now()
        payout.save(update_fields=["status", "paid_at"])

        serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(serializer.data)

    @action(detail=True, methods=["patch"])
    def fail(self, request, pk=None):
        """PATCH /api/payments/payouts/{id}/fail/ — Admin: mark as failed."""
        if not request.user.is_staff:
            raise PermissionDenied("Admin only")

        payout = self.get_object()
        payout.status = PayoutStatus.FAILED
        payout.save(update_fields=["status"])

        serializer = DriverPayoutSerializer(payout, context={"request": request})
        return Response(serializer.data)
```

### 5.4 Extend `apps/payments/urls.py`

The router will automatically generate the standard endpoints. The custom actions (`request`, `my`, `process`, `complete`, `fail`) are already handled by the `@action` decorators.

```python
# Just ensure DriverPayoutViewSet is registered in the router
router.register(r"payouts", DriverPayoutViewSet, basename="payout")
```

### 5.5 Add Tests

Create `backend/tests/test_driver_payout.py`:

```python
"""
Tests for Driver Payout feature.
"""
import pytest
from decimal import Decimal
from rest_framework.test import APIClient
from rest_framework import status
from apps.payments.models import DriverPayout, PaymentMethodLookup
from apps.rides.models import Ride, RideStatus, RideLeg, Location, RideModeLookup
from apps.accounts.models import User, Passenger, Driver
from apps.core.enums import UserRole, PaymentMethod, PayoutStatus, RideMode, RideStatus
from apps.payments.services import PayoutService, GatewayAdapter


pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def driver_user():
    user = User.objects.create(
        phone="09181234567", full_name="Driver One", user_role=UserRole.DRIVER
    )
    driver = Driver.objects.create(
        user=user, license_number="LIC123", accreditation_status="VERIFIED", is_online=True
    )
    return user, driver


@pytest.fixture
def passenger_user():
    user = User.objects.create(
        phone="09171234567", full_name="Passenger One", user_role=UserRole.PASSENGER
    )
    passenger = Passenger.objects.create(
        user=user, home_address="Home", gcash_number="09171234567"
    )
    return user, passenger


@pytest.fixture
def completed_ride(driver_user, passenger_user):
    driver_user_obj, driver = driver_user
    passenger_user_obj, passenger = passenger_user

    origin = Location.objects.create(latitude=14.5995, longitude=120.9842, city="Manila")
    dest = Location.objects.create(latitude=14.5547, longitude=121.0244, city="Makati")
    mode = RideModeLookup.objects.get(mode_code=RideMode.CAR)

    ride = Ride.objects.create(
        passenger=passenger, driver=driver, status=RideStatus.COMPLETED,
        mode=mode, pickup_location=origin, dropoff_location=dest,
        fare_amount=Decimal("150.00"),
    )
    RideLeg.objects.create(
        ride=ride, leg_no=1, mode=mode, origin_location=origin, dest_location=dest,
        fare=Decimal("150.00"), status=RideStatus.COMPLETED
    )
    return ride


@pytest.fixture
def gcash_method():
    return PaymentMethodLookup.objects.get_or_create(
        method_code=PaymentMethod.GCASH,
        defaults={"method_name": "GCash", "is_digital": True, "gateway_name": "GCash"}
    )[0]


class TestGatewayAdapterPayout:
    """Unit tests for gateway disbursement."""

    def test_disburse_gcash(self):
        result = GatewayAdapter.disburse(Decimal("500.00"), PaymentMethod.GCASH, "test-ref")
        assert result["success"] is True
        assert result["gateway_ref"].startswith("SIM-GCASH-PAYOUT-")


class TestPayoutService:
    """Unit tests for PayoutService."""

    def test_get_available_earnings(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        available = PayoutService.get_available_earnings(driver)
        # 150 * 0.9 (10% commission) = 135
        assert available == Decimal("135.00")

    def test_request_payout(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        assert payout.status == PayoutStatus.REQUESTED
        assert payout.amount == Decimal("100.00")
        assert payout.method.method_code == PaymentMethod.GCASH

    def test_request_payout_insufficient_earnings(self, driver_user, gcash_method):
        _, driver = driver_user
        # No completed rides, available = 0
        with pytest.raises(ValueError, match="Insufficient earnings"):
            PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

    def test_process_payout(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        processed = PayoutService.process_payout(payout)

        assert processed.status == PayoutStatus.PAID
        assert processed.gateway_ref.startswith("SIM-GCASH-PAYOUT-")
        assert processed.paid_at is not None

    def test_process_payout_not_requested(self, completed_ride, driver_user, gcash_method):
        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)
        # Manually change status
        payout.status = PayoutStatus.PAID
        payout.save()

        with pytest.raises(ValueError, match="Only REQUESTED payouts can be processed"):
            PayoutService.process_payout(payout)


class TestDriverPayoutAPI:
    """API tests for driver payout endpoints."""

    def test_request_payout(self, api_client, completed_ride, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payouts/request/"
        data = {"amount": "100.00", "method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "REQUESTED"
        assert response.data["amount"] == "100.00"

    def test_request_payout_insufficient(self, api_client, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        url = "/api/payments/payouts/request/"
        data = {"amount": "100.00", "method_code": "GCASH"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Insufficient earnings" in str(response.data)

    def test_list_my_payouts(self, api_client, completed_ride, driver_user, gcash_method):
        user, driver = driver_user
        api_client.force_authenticate(user=user)

        # Create a payout first
        PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = "/api/payments/payouts/my/"
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1

    def test_admin_process_payout(self, api_client, completed_ride, driver_user, gcash_method):
        # Create admin user
        admin_user = User.objects.create(
            phone="09190000000", full_name="Admin", user_role=UserRole.ADMIN, is_staff=True, is_superuser=True
        )
        api_client.force_authenticate(user=admin_user)

        _, driver = driver_user
        payout = PayoutService.request_payout(driver, Decimal("100.00"), PaymentMethod.GCASH)

        url = f"/api/payments/payouts/{payout.id}/process/"
        response = api_client.patch(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "PAID"
        assert response.data["gateway_ref"].startswith("SIM-GCASH-PAYOUT-")
```

---

## 6. Verification Checklist

Run these after implementation:

```bash
# 1. Run driver payout tests
cd backend && python -m pytest tests/test_driver_payout.py -v

# 2. Full suite still passes
python -m pytest --tb=short

# 3. Manual API test (requires running server)
# Terminal 1: python manage.py runserver
# Terminal 2: curl to test endpoints

# Example: Driver requests payout
# curl -X POST http://localhost:8000/api/payments/payouts/request/ \
#   -H "Authorization: Token <driver_token>" \
#   -H "Content-Type: application/json" \
#   -d '{"amount": "100.00", "method_code": "GCASH"}'

# Example: Admin processes payout
# curl -X PATCH http://localhost:8000/api/payments/payouts/<payout_id>/process/ \
#   -H "Authorization: Token <admin_token>"
```

---

## 7. Files Created / Modified

| File | Action |
|------|--------|
| `apps/payments/serializers.py` | **Modify** — Add `DriverPayoutSerializer`, `RequestPayoutSerializer` |
| `apps/payments/services.py` | **Modify** — Add `GatewayAdapter.disburse()`, `PayoutService` |
| `apps/payments/views.py` | **Modify** — Add `DriverPayoutViewSet` |
| `apps/payments/urls.py` | **Modify** — Register `DriverPayoutViewSet` |
| `tests/test_driver_payout.py` | **Create** — comprehensive tests |

---

## 8. Notes & Gotchas

1. **Earnings calculation uses commission** — The platform takes 10% commission (from `PLATFORM_CONFIG`). Available earnings = completed ride fares × (1 - commission) - already paid out.

2. **Driver cannot request more than available** — `PayoutService.request_payout()` validates against `get_available_earnings()`.

3. **Gateway disbursement is simulated** — `GatewayAdapter.disburse()` always succeeds for demo. Uses `SIM-{METHOD}-PAYOUT-` prefix.

4. **Admin controls processing** — Driver requests payout (REQUESTED). Admin processes (PROCESSING → PAID/FAILED). This mimics real operations where an operator reviews before disbursing.

5. **Payout is separate from wallet** — `DRIVER_PAYOUT` is driver-scoped; `WALLET` is passenger-scoped. No shared table.

6. **Earnings from completed rides only** — Only rides with `status=COMPLETED` count toward available earnings.

7. **Commission rate from PLATFORM_CONFIG** — In production, read the rate from `PLATFORM_CONFIG` key `COMMISSION_RATE`. For MVP, hardcode 10%.

---

## 9. Related Design Decisions

- **D-64** — Booking fee is ₱3.00 flat on all modes, charged once per ride (recorded in Phase 2)
- **D-70** — Composite keys implemented as surrogate `id` + `UniqueConstraint`

---

## 10. Next Steps

After Step 3.12:
- **Phase 4 — Frontend** (Days 23–27)

---

## 11. Fixes & Errors Encountered

### Fix 1: `get_available_earnings()` must subtract committed payouts (REQUESTED, PROCESSING, PAID)
**Error:** `test_request_payout_partial` failed — after requesting 100 + 35 = 135 (all available), a third request for 1.00 should fail but didn't because only PAID payouts were subtracted.

**Root Cause:** The earnings calculation only subtracted PAID payouts, but REQUESTED and PROCESSING payouts are also committed and should reduce available earnings.

**Fix:** Updated `PayoutService.get_available_earnings()` to subtract all committed payout statuses:
```python
committed_statuses = [PayoutStatus.REQUESTED, PayoutStatus.PROCESSING, PayoutStatus.PAID]
committed = DriverPayout.objects.filter(
    driver=driver,
    status__in=committed_statuses
).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
```

### Fix 2: DriverPayoutViewSet missing `list` method for `my` action
**Error:** `AttributeError: 'DriverPayoutViewSet' object has no attribute 'list'` when calling `/api/payments/payouts/my/`.

**Root Cause:** The ViewSet inherited from `GenericViewSet` without `ListModelMixin`, but the `my` action calls `self.list(request)`.

**Fix:** Changed inheritance to include `ListModelMixin` and `RetrieveModelMixin`:
```python
class DriverPayoutViewSet(ListModelMixin, RetrieveModelMixin, viewsets.GenericViewSet):
```

### Fix 3: ValueError not caught in API view — returns 500 instead of 400
**Error:** `test_request_payout_insufficient` failed with 500 Internal Server Error when driver has insufficient earnings.

**Root Cause:** `PayoutService.request_payout()` raises `ValueError` which wasn't caught in the view, causing an unhandled exception.

**Fix:** Added try/except in the `request` action:
```python
try:
    payout = PayoutService.request_payout(...)
except ValueError as e:
    return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
```

### Fix 4: Pagination breaks API list response format
**Error:** `test_list_my_payouts` failed with `KeyError: 0` — `response.data` was a paginated dict (`{'count': 1, 'results': [...]}`) not a list.

**Root Cause:** REST_FRAMEWORK default pagination (PageNumberPagination, PAGE_SIZE=20) wraps list responses.

**Fix:** Disabled pagination for this ViewSet:
```python
pagination_class = None
```

### Fix 5: Driver model reference uses `user_id` not `id`
**Error:** Various log statements and potential queries used `driver.id` but Driver's PK is `user_id` (OneToOneField with `primary_key=True`).

**Fix:** Updated all references in services.py to use `driver.user_id`:
```python
logger.info(f"Payout {payout.id} requested by driver {driver.user_id} for {amount}")
logger.info(f"Payout {payout.id} completed for driver {payout.driver.user_id}")
```