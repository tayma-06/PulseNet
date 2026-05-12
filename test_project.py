import json
import pytest
from project import (
    MaxHeap, PulseNetEngine, SegmentTree, Trie,
        bucket_to_time, normalize_hashtag, time_to_bucket, validate_time_string
        )

        @pytest.fixture
        def engine(tmp_path):
            return PulseNetEngine(tmp_path / "data.json")

            @pytest.mark.parametrize("time_str, expected", [("00:00", True), ("23:59", True), ("24:00", False), ("10:99", False), ("abc", False)])
            def test_validate_time(time_str, expected):
                assert validate_time_string(time_str) is expected

                def test_helpers():
                    assert time_to_bucket("01:30") == 90 and bucket_to_time(90) == "01:30"
                        assert normalize_hashtag("AI") == "#ai" and normalize_hashtag("#Python") == "#python"

                        def test_data_structures():
                            t = Trie()
                                for tag in ["#ai", "#ai", "#ai_tools", "#aiplus"]: t.insert(tag)
                                    res = t.autocomplete("#ai")
                                        assert res[0] == ("#ai", 2) and ("#ai_tools", 1) in res and ("#aiplus", 1) in res

                                            h = MaxHeap()
                                                for p, v in [(3, "c"), (9, "a"), (5, "b")]: h.insert(p, v)
                                                    assert set(h.top_k(2)) == {(9, "a"), (5, "b")}

                                                        st = SegmentTree(10)
                                                            for idx, val in [(2, 1), (2, 3), (7, 5)]: st.update(idx, val)
                                                                assert [st.query(2, 2), st.query(0, 9), st.query(3, 6)] == [4, 9, 0]

                                                                def test_engine_core(engine):
                                                                    assert "No users yet." in engine.execute("users")
                                                                        assert "User created: @a" in engine.execute("add_user a")
                                                                            engine.execute("add_user b")
                                                                                assert "Follow recorded: @a -> @b" in engine.execute("follow a b")

                                                                                    for cmd in ['post b "hi" #b', 'post a "hey" #a']: engine.execute(cmd)
                                                                                        feed = engine.execute("feed a 5")
                                                                                            assert "@a #2 hey" in feed and "@b #1 hi" in feed

                                                                                            def test_engine_social_and_search(engine):
                                                                                                cmds = [
                                                                                                        "add_user a", "add_user b", "add_user c", "follow b a", "follow c b",
                                                                                                                'post a "msg" #ai #python', 'post a "t" #ai_tools',
                                                                                                                        "share 1 a", "share 1 b"
                                                                                                                            ]
                                                                                                                                for cmd in cmds: engine.execute(cmd)

                                                                                                                                    trace = engine.execute("trace 1")
                                                                                                                                        assert all(x in trace for x in ["Generation 0: @a", "Generation 1: @b", "Generation 2: @c", "Total reach: 2"])
                                                                                                                                            assert "#ai" in engine.execute("trend 3")
                                                                                                                                                assert "#ai_tools" in engine.execute("search #ai")
                                                                                                                                                    assert "Posts between 00:00 and 23:59" in engine.execute("range 00:00 23:59")

                                                                                                                                                    def test_engine_history_and_persistence(engine, tmp_path):
                                                                                                                                                        engine.execute("add_user a")
                                                                                                                                                            engine.execute('post a "first" #a')

                                                                                                                                                                assert "Undid:" in engine.execute("undo") and "Posts: 0" in engine.execute("stats")
                                                                                                                                                                    assert "Redid:" in engine.execute("redo") and "Posts: 1" in engine.execute("stats")

                                                                                                                                                                        reloaded = PulseNetEngine(tmp_path / "data.json")
                                                                                                                                                                            assert "first" in reloaded.execute("feed a 5")
                                                                                                                                                                                assert json.loads((tmp_path / "data.json").read_text())["next_post_id"] == 2
                                                                                                                                                                                    assert engine.execute("trand 5") == "Unknown command."
                                                                                                                                                        