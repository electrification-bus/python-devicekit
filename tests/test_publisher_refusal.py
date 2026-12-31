"""A value the SDK refuses is not committed, so it is retried rather than lost.

`Publisher` caches what it last published so that an unchanged value is not republished.
If a refused value entered that cache, the cache would claim the broker holds something
it does not, and the next round carrying the same value would diff to nothing and
publish nothing: the topic would keep a stale value indefinitely, with one log line at
the first refusal and silence after it.

The refusal is produced here the way a real one arises, by publishing a value outside a
property's declared `$format` and letting the SDK reject it, rather than by stubbing
`set_value`.
"""

from __future__ import annotations

import logging

import pytest

from ebus_devicekit import Publisher
from tests.conftest import STATE, PahoRecorder, bag, topic


def test_a_declared_value_publishes(published: Publisher, rec: PahoRecorder) -> None:
    assert published.publish(bag("OPEN")) == [STATE]
    assert topic(rec) == "OPEN"


def test_a_refused_value_is_not_published_and_not_returned(
    published: Publisher, rec: PahoRecorder
) -> None:
    published.publish(bag("OPEN"))
    assert published.publish(bag("AJAR")) == []
    assert topic(rec) == "OPEN", "the broker must keep the last value it accepted"


def test_a_refused_value_is_retried_rather_than_cached(
    published: Publisher, rec: PahoRecorder, caplog: pytest.LogCaptureFixture
) -> None:
    """The regression: committing a refusal makes the second attempt a no-op, which is
    what turns a loud failure into a permanently stale topic."""

    def ours() -> int:
        # The SDK logs its own refusal, so count only this package's records.
        return sum(r.name == "ebus_devicekit.publisher" for r in caplog.records)

    published.publish(bag("OPEN"))
    with caplog.at_level(logging.WARNING):
        published.publish(bag("AJAR"))
        assert ours() == 1
        published.publish(bag("AJAR"))
        assert ours() == 2, "a repeated refusal must warn every round, not only the first"


def test_a_refusal_does_not_block_the_next_good_value(
    published: Publisher, rec: PahoRecorder
) -> None:
    published.publish(bag("OPEN"))
    published.publish(bag("AJAR"))
    assert published.publish(bag("CLOSED")) == [STATE]
    assert topic(rec) == "CLOSED"


def test_an_unchanged_value_is_not_republished(published: Publisher) -> None:
    """The diff-only guarantee the cache exists for, which the fix must not weaken."""
    assert published.publish(bag("OPEN")) == [STATE]
    assert published.publish(bag("OPEN")) == []
