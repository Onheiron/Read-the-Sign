"""Hours as people say them."""


def span(hours: float) -> str:
    total = round(hours * 60)
    h, m = divmod(total, 60)
    if h and m:
        return f"{h}h {m:02d}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def guess(hours: float, exact: bool) -> str:
    if exact:
        return span(hours)
    return f"about {max(1, round(hours))}h"
