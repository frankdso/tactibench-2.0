"""Everything generated from the entries, rewritten together after anything changes them."""

from .corpus import check


def refresh():
    from . import card, coverage, validation

    report = check()
    if report.errors:
        return False
    coverage.save(report)
    card.save(report)
    validation.save(report)
    return True


def stale(report):
    from . import card, coverage, validation

    return [name for name, module in (("results/coverage.json", coverage), ("results/benchmark_card.json", card),
                                      ("results/validation_report.json", validation)) if module.stale(report)]
