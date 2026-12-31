from ebus_devicekit.property_bag import PropertyBag, PropertyDiffer


def _bag(*items: tuple[str, str, str, object]) -> PropertyBag:
    bag = PropertyBag(values={})
    for ec, iid, pp, value in items:
        bag.set(ec, iid, pp, value)
    return bag


def test_first_diff_emits_all_keys() -> None:
    differ = PropertyDiffer(
        all_keys=[
            ("branch", "c1", "meter/active-power"),
            ("branch", "c1", "meter/relay"),
        ]
    )
    bag = _bag(
        ("branch", "c1", "meter/active-power", 200.0),
        ("branch", "c1", "meter/relay", "CLOSED"),
    )
    changes = differ.diff(bag)
    assert len(changes) == 2
    differ.commit(changes)


def test_unchanged_diff_returns_empty() -> None:
    differ = PropertyDiffer(all_keys=[("branch", "c1", "meter/active-power")])
    bag = _bag(("branch", "c1", "meter/active-power", 200.0))
    differ.commit(differ.diff(bag))
    assert differ.diff(bag) == []


def test_changed_value_returns_only_changed_key() -> None:
    differ = PropertyDiffer(
        all_keys=[
            ("branch", "c1", "meter/active-power"),
            ("branch", "c1", "meter/relay"),
        ]
    )
    differ.commit(
        differ.diff(
            _bag(
                ("branch", "c1", "meter/active-power", 200.0),
                ("branch", "c1", "meter/relay", "CLOSED"),
            )
        )
    )
    bag2 = _bag(
        ("branch", "c1", "meter/active-power", 205.0),
        ("branch", "c1", "meter/relay", "CLOSED"),
    )
    changes = differ.diff(bag2)
    assert len(changes) == 1
    assert changes[0][0] == ("branch", "c1", "meter/active-power")


def test_sparse_bag_does_not_clear_absent_keys() -> None:
    differ = PropertyDiffer(all_keys=[("branch", "c1", "meter/active-power")])
    differ.commit(differ.diff(_bag(("branch", "c1", "meter/active-power", 200.0))))
    sparse = PropertyBag(values={})
    assert differ.diff(sparse) == []


def test_change_set_is_sorted() -> None:
    differ = PropertyDiffer(
        all_keys=[
            ("branch", "c2", "meter/active-power"),
            ("branch", "c1", "meter/active-power"),
            ("meter", "p1", "core/software-version"),
        ]
    )
    bag = _bag(
        ("branch", "c2", "meter/active-power", 2.0),
        ("branch", "c1", "meter/active-power", 1.0),
        ("meter", "p1", "core/software-version", "r2026"),
    )
    changes = differ.diff(bag)
    keys = [k for k, _ in changes]
    assert keys == sorted(keys)
