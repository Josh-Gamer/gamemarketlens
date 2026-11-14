"""Independent exact three-policy split; no relaxed role or write predicates."""


def verify(before, after):
    expected = {(row["name"], row["polname"]): row for row in before}
    assert len(expected) == len(before)
    guard = "gmi.password_business_guard(owner_user_id)"
    owned = (
        "((owner_user_id = (NULLIF(current_setting('app.current_user_id'::text, "
        "true), ''::text))::uuid) AND " + guard + ")"
    )
    for table, name, permissive, predicate in (
        ("automatic_reports", "password_business_access", False, guard),
        ("automatic_report_artifacts", "password_business_access", False, guard),
        ("daily_product_attempts", "daily_product_attempts_owned", True, owned),
    ):
        row = expected.pop((table, name))
        assert row == dict(
            name=table,
            polname=name,
            roles=["gmi_authenticated_runtime"],
            polcmd="*",
            polpermissive=permissive,
            using_expression=predicate,
            check_expression=predicate,
        )
        expected[table, name] = dict(
            row,
            polcmd="r",
            using_expression=predicate.replace(
                "gmi.password_business_guard(", "gmi.password_saved_read_guard("
            ),
            check_expression=None,
        )
        for suffix, command, using, check in (
            ("insert", "a", None, predicate),
            ("update", "w", predicate, predicate),
            ("delete", "d", predicate, None),
        ):
            key = table, name + "_" + suffix
            assert key not in expected
            expected[key] = dict(
                row,
                polname=key[1],
                polcmd=command,
                using_expression=using,
                check_expression=check,
            )
    actual = {(row["name"], row["polname"]): row for row in after}
    assert len(actual) == len(after) == len(before) + 9
    assert actual == expected
