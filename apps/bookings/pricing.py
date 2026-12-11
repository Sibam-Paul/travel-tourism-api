# apps/bookings/pricing.py
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

GST_RATE = Decimal("0.05")
TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class PriceBreakdown:
    base_price_per_person: Decimal
    food_surcharge_per_person: Decimal
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal


def _money(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def calculate_booking_price(
    base_price_per_person: Decimal,
    num_travelers: int,
    selected_food: str,
    non_veg_surcharge_per_person: Decimal = Decimal("0.00"),
) -> PriceBreakdown:
    base = Decimal(str(base_price_per_person))
    surcharge = (
        Decimal(str(non_veg_surcharge_per_person))
        if selected_food == "NON_VEG"
        else Decimal("0.00")
    )
    travelers = Decimal(num_travelers)

    subtotal = _money((base + surcharge) * travelers)
    tax = _money(subtotal * GST_RATE)
    total = _money(subtotal + tax)

    return PriceBreakdown(
        base_price_per_person=_money(base),
        food_surcharge_per_person=_money(surcharge),
        subtotal_amount=subtotal,
        tax_amount=tax,
        total_amount=total,
    )