import calendar
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}
MAX_AMOUNT = Decimal("99999999.99")
CENT = Decimal("0.01")


def parse_amount(value, *, allow_zero=False):
    try:
        amount = Decimal(str(value))
        if (
            amount.is_finite()
            and (0 if allow_zero else CENT) <= amount <= MAX_AMOUNT
            and amount == amount.quantize(CENT)
        ):
            return amount.quantize(CENT)
    except InvalidOperation:
        pass
    raise ValueError("Enter a valid amount with up to two decimal places.")


def parse_date(value):
    if not isinstance(value, str):
        raise ValueError("Use YYYY-MM-DD.")
    try:
        result = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Use YYYY-MM-DD.") from None
    if result.isoformat() != value:
        raise ValueError("Use YYYY-MM-DD.")
    return result


def custom_dates(start, end):
    if not start and not end:
        return None, None
    start_date, end_date = parse_date(start), parse_date(end)
    return min(start_date, end_date), max(start_date, end_date)


def account_today(timezone):
    try:
        zone = ZoneInfo(timezone)
    except (TypeError, ValueError, ZoneInfoNotFoundError):
        zone = ZoneInfo("UTC")
    return datetime.now(zone).date()


def money(amount, currency="USD"):
    symbol = CURRENCY_SYMBOLS.get(currency)
    return f"{symbol or currency + ' '}{amount:,.2f}"


def period_bounds(period, reference, offset=0):
    if period == "weekly":
        start = reference - timedelta(days=reference.weekday()) + timedelta(weeks=offset)
        return start, start + timedelta(days=6)
    if period == "yearly":
        year = reference.year + offset
        return date(year, 1, 1), date(year, 12, 31)
    year, month = divmod(reference.year * 12 + reference.month - 1 + offset, 12)
    month += 1
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def preferences_values(currency, timezone):
    currency = currency.strip().upper() if isinstance(currency, str) else None
    if currency not in CURRENCY_SYMBOLS:
        raise ValueError("Choose USD, EUR, GBP, or INR.")
    try:
        if not isinstance(timezone, str) or len(timezone) > 64:
            raise ValueError
        ZoneInfo(timezone)
    except (ValueError, ZoneInfoNotFoundError):
        raise ValueError("Choose a valid timezone.") from None
    return currency, timezone
