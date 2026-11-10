from pylette.src.cli_utils import RecentlyCompletedDisplay


def test_long_task_name_truncated_to_max_width():
    display = RecentlyCompletedDisplay(num_items=5, max_text_width=20)
    display.add_completed_task(1, "a" * 60, [])
    stored = display.items[0]["name"]
    assert len(stored) <= 20
    assert stored.endswith("...")


def test_short_task_name_kept_verbatim():
    display = RecentlyCompletedDisplay(num_items=5, max_text_width=20)
    display.add_completed_task(1, "short-name", [])
    assert display.items[0]["name"] == "short-name"
