from debug import DebugFeed


def test_debug_feed():
    feed = DebugFeed()
    line = feed.next()
    # 日志行应包含时间戳和级别
    assert line[:4].isdigit()  # 年份
    assert any(level in line for level in ["DEBUG", "INFO", "WARN", "ERROR"])
    assert len(feed.lines(4, width=80)) == 4
