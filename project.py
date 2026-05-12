from __future__ import annotations

import copy
import json
import re
import shlex
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_FILE = Path("pulsenet_data.json")
HASHTAG_RE = re.compile(r"#([a-zA-Z0-9_]+)")
MINUTES_PER_DAY = 24 * 60
RECENT_WINDOW = 500


@dataclass(slots=True)
class User:
    username: str
    display_name: str
    created_at: str


@dataclass(slots=True)
class Post:
    post_id: int
    author: str
    minute_bucket: int
    content: str
    hashtags: list[str]
    created_at: str


@dataclass(slots=True)
class Follow:
    follower: str
    followee: str
    created_at: str


@dataclass(slots=True)
class ShareEvent:
    post_id: int
    from_user: str
    to_user: str
    minute_bucket: int
    created_at: str


@dataclass(slots=True)
class Change:
    command: str
    before: dict[str, Any]
    after: dict[str, Any]


@dataclass(slots=True)
class UserNode:
    username: str
    display_name: str
    followers: set[str] = field(default_factory=set)
    following: set[str] = field(default_factory=set)
    posts: list[Post] = field(default_factory=list)


@dataclass(slots=True)
class ShareNode:
    username: str
    minute_bucket: int
    parent: ShareNode | None = None
    children: list[ShareNode] = field(default_factory=list)


@dataclass
class TrieNode:
    children: dict[str, "TrieNode"] = field(default_factory=dict)
    is_end: bool = False
    freq: int = 0


class Trie:
    def __init__(self) -> None:
        self.root = TrieNode()

    def insert(self, word: str) -> None:
        node = self.root
        for ch in word:
            node = node.children.setdefault(ch, TrieNode())
        node.is_end = True
        node.freq += 1

    def autocomplete(self, prefix: str) -> list[tuple[str, int]]:
        node = self.root
        for ch in prefix:
            if ch not in node.children:
                return []
            node = node.children[ch]

        results: list[tuple[str, int]] = []
        self._collect(node, prefix, results)
        return sorted(results, key=lambda item: (-item[1], item[0]))

    def _collect(self, node: TrieNode, path: str, out: list[tuple[str, int]]) -> None:
        if node.is_end:
            out.append((path, node.freq))
        for ch, child in node.children.items():
            self._collect(child, path + ch, out)


class MaxHeap:
    def __init__(self) -> None:
        self.data: list[tuple[int, str]] = []

    def insert(self, priority: int, value: str) -> None:
        self.data.append((priority, value))
        self._sift_up(len(self.data) - 1)

    def extract_max(self) -> tuple[int, str]:
        if not self.data:
            raise IndexError("heap is empty")

        self.data[0], self.data[-1] = self.data[-1], self.data[0]
        item = self.data.pop()
        if self.data:
            self._sift_down(0)
        return item

    def top_k(self, k: int) -> list[tuple[int, str]]:
        extracted = [self.extract_max() for _ in range(min(k, len(self.data)))]
        for item in extracted:
            self.insert(*item)
        return extracted

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self.data[idx][0] <= self.data[parent][0]:
                break
            self.data[idx], self.data[parent] = self.data[parent], self.data[idx]
            idx = parent

    def _sift_down(self, idx: int) -> None:
        n = len(self.data)
        while True:
            best = idx
            left = 2 * idx + 1
            right = 2 * idx + 2

            if left < n and self.data[left][0] > self.data[best][0]:
                best = left
            if right < n and self.data[right][0] > self.data[best][0]:
                best = right
            if best == idx:
                return

            self.data[idx], self.data[best] = self.data[best], self.data[idx]
            idx = best


class SegmentTree:
    def __init__(self, n: int) -> None:
        self.n = n
        self.tree = [0] * (4 * n)

    def update(self, idx: int, delta: int) -> None:
        self._update(1, 0, self.n - 1, idx, delta)

    def query(self, left: int, right: int) -> int:
        if left > right:
            raise ValueError("left cannot be greater than right")
        return self._query(1, 0, self.n - 1, left, right)

    def _update(self, node: int, lo: int, hi: int, idx: int, delta: int) -> None:
        if lo == hi:
            self.tree[node] += delta
            return

        mid = (lo + hi) // 2
        if idx <= mid:
            self._update(node * 2, lo, mid, idx, delta)
        else:
            self._update(node * 2 + 1, mid + 1, hi, idx, delta)
        self.tree[node] = self.tree[node * 2] + self.tree[node * 2 + 1]

    def _query(self, node: int, lo: int, hi: int, ql: int, qr: int) -> int:
        if qr < lo or hi < ql:
            return 0
        if ql <= lo and hi <= qr:
            return self.tree[node]

        mid = (lo + hi) // 2
        return self._query(node * 2, lo, mid, ql, qr) + self._query(node * 2 + 1, mid + 1, hi, ql, qr)


class History:
    def __init__(self) -> None:
        self.undo_stack: list[Change] = []
        self.redo_stack: list[Change] = []

    def push(self, change: Change) -> None:
        self.undo_stack.append(change)
        self.redo_stack.clear()

    def undo(self) -> Change | None:
        if not self.undo_stack:
            return None
        item = self.undo_stack.pop()
        self.redo_stack.append(item)
        return item

    def redo(self) -> Change | None:
        if not self.redo_stack:
            return None
        item = self.redo_stack.pop()
        self.undo_stack.append(item)
        return item


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def time_to_bucket(value: str) -> int:
    try:
        hour, minute = map(int, value.split(":"))
    except Exception as exc:
        raise ValueError("time must be HH:MM") from exc

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("time must be HH:MM")
    return hour * 60 + minute


def bucket_to_time(bucket: int) -> str:
    return f"{bucket // 60:02d}:{bucket % 60:02d}"


def validate_time_string(value: str) -> bool:
    try:
        time_to_bucket(value)
        return True
    except ValueError:
        return False


def normalize_username(name: str) -> str:
    value = name.strip().lower().lstrip("@")
    if not value:
        raise ValueError("invalid username")
    return value


def normalize_hashtag(tag: str) -> str:
    value = tag.strip().lower()
    if not value.startswith("#"):
        value = "#" + value
    body = value[1:]
    if not body or not all(ch.isalnum() or ch == "_" for ch in body):
        raise ValueError("invalid hashtag")
    return value


def extract_hashtags(text: str) -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    for match in HASHTAG_RE.findall(text):
        tag = f"#{match.lower()}"
        if tag not in seen:
            seen.add(tag)
            tags.append(tag)
    return tags


class PulseNetEngine:
    def __init__(self, storage_path: Path | str = DATA_FILE) -> None:
        self.storage_path = Path(storage_path)
        self.history = History()
        self.state: dict[str, Any] = {
            "users": [],
            "posts": [],
            "follows": [],
            "shares": [],
            "next_post_id": 1,
        }

        if self.storage_path.exists():
            with self.storage_path.open("r", encoding="utf-8") as fh:
                self.state = json.load(fh)

        self._rebuild()

    def save(self) -> None:
        with self.storage_path.open("w", encoding="utf-8") as fh:
            json.dump(self.state, fh, indent=2, ensure_ascii=False)

    def _snapshot(self) -> dict[str, Any]:
        return copy.deepcopy(self.state)

    def _restore(self, snapshot: dict[str, Any]) -> None:
        self.state = copy.deepcopy(snapshot)
        self._rebuild()
        self.save()

    def _commit(self, command: str, before: dict[str, Any]) -> None:
        after = self._snapshot()
        if before != after:
            self.history.push(Change(command, before, after))
            self.save()

    def _current_bucket(self) -> int:
        return time_to_bucket(datetime.now().strftime("%H:%M"))

    def _rebuild(self) -> None:
        self.users = [User(**item) for item in self.state["users"]]
        self.posts = [Post(**item) for item in self.state["posts"]]
        self.follows = [Follow(**item) for item in self.state["follows"]]
        self.shares = [ShareEvent(**item) for item in self.state["shares"]]

        self.users_by_name = {user.username: user for user in self.users}
        self.posts_by_id = {post.post_id: post for post in self.posts}

        self.user_nodes: dict[str, UserNode] = {
            user.username: UserNode(user.username, user.display_name) for user in self.users
        }
        self.share_roots: dict[int, ShareNode] = {}
        self.share_lookup: dict[tuple[int, str], ShareNode] = {}

        self.trie = Trie()
        self.segment_tree = SegmentTree(MINUTES_PER_DAY)

        for relation in self.follows:
            if relation.follower in self.user_nodes and relation.followee in self.user_nodes:
                self.user_nodes[relation.follower].following.add(relation.followee)
                self.user_nodes[relation.followee].followers.add(relation.follower)

        ordered_posts = sorted(self.posts, key=lambda post: (post.minute_bucket, post.post_id))
        self.recent_posts = ordered_posts[-RECENT_WINDOW:]

        for post in ordered_posts:
            if post.author in self.user_nodes:
                self.user_nodes[post.author].posts.append(post)
            self.segment_tree.update(post.minute_bucket, 1)
            for tag in post.hashtags:
                self.trie.insert(tag)

            root = ShareNode(username=post.author, minute_bucket=post.minute_bucket)
            self.share_roots[post.post_id] = root
            self.share_lookup[(post.post_id, post.author)] = root

        for event in sorted(self.shares, key=lambda item: (item.minute_bucket, item.created_at)):
            parent = self.share_lookup.get((event.post_id, event.from_user))
            if parent is None:
                continue
            if (event.post_id, event.to_user) in self.share_lookup:
                continue

            child = ShareNode(username=event.to_user, minute_bucket=event.minute_bucket, parent=parent)
            parent.children.append(child)
            self.share_lookup[(event.post_id, event.to_user)] = child

    def add_user(self, username: str, display_name: str | None = None) -> str:
        uname = normalize_username(username)
        if uname in self.users_by_name:
            raise ValueError("user already exists")

        user = User(username=uname, display_name=display_name or uname, created_at=now_iso())
        self.state["users"].append(asdict(user))
        self._rebuild()
        return f"User created: @{uname}"

    def follow_user(self, follower: str, followee: str) -> str:
        src = normalize_username(follower)
        dst = normalize_username(followee)

        if src == dst:
            raise ValueError("cannot follow yourself")
        if src not in self.users_by_name or dst not in self.users_by_name:
            raise ValueError("user not found")
        if dst in self.user_nodes[src].following:
            raise ValueError("already following")

        self.state["follows"].append(asdict(Follow(src, dst, now_iso())))
        self._rebuild()
        return f"Follow recorded: @{src} -> @{dst}"

    def add_post(self, author: str, content: str, extra_tags: list[str]) -> str:
        uname = normalize_username(author)
        if uname not in self.users_by_name:
            raise ValueError("user not found")

        tags = extract_hashtags(content)
        tags.extend(normalize_hashtag(tag) for tag in extra_tags)
        tags = list(dict.fromkeys(tags))

        post = Post(
            post_id=self.state["next_post_id"],
            author=uname,
            minute_bucket=self._current_bucket(),
            content=content.strip(),
            hashtags=tags,
            created_at=now_iso(),
        )
        self.state["posts"].append(asdict(post))
        self.state["next_post_id"] += 1
        self._rebuild()
        return f"Post created: #{post.post_id} by @{uname}"

    def share_post(self, post_id: int, username: str) -> str:
        uname = normalize_username(username)
        if post_id not in self.posts_by_id:
            raise ValueError("post not found")
        if uname not in self.user_nodes:
            raise ValueError("user not found")
        if (post_id, uname) not in self.share_lookup:
            raise ValueError(f"@{uname} does not have post #{post_id} yet")

        followers = sorted(self.user_nodes[uname].followers)
        if not followers:
            return f"Post #{post_id} not shared – @{uname} has no followers"

        current_bucket = self._current_bucket()
        shared_count = 0
        for follower in followers:
            if (post_id, follower) in self.share_lookup:
                continue
            event = ShareEvent(
                post_id=post_id,
                from_user=uname,
                to_user=follower,
                minute_bucket=current_bucket,
                created_at=now_iso(),
            )
            self.state["shares"].append(asdict(event))
            shared_count += 1

        if shared_count == 0:
            return f"Post #{post_id} not shared (all followers already have it)."

        self._rebuild()
        return f"Post #{post_id} shared to {shared_count} follower(s) by @{uname}"

    def feed_for_user(self, username: str, limit: int = 5) -> str:
        uname = normalize_username(username)
        if uname not in self.user_nodes:
            raise ValueError("user not found")

        visible_authors = {uname} | self.user_nodes[uname].following
        posts = sorted(
            (post for author in visible_authors for post in self.user_nodes[author].posts),
            key=lambda post: (post.minute_bucket, post.post_id),
            reverse=True,
        )
        if not posts:
            return "No posts found."

        lines = [f"Home feed for @{uname}:"]
        for post in posts[:limit]:
            lines.append(f"[{bucket_to_time(post.minute_bucket)}] @{post.author} #{post.post_id} {post.content}")
        return "\n".join(lines)

    def trend_top(self, n: int = 5) -> str:
        counts: dict[str, int] = {}
        for post in self.recent_posts:
            for tag in post.hashtags:
                counts[tag] = counts.get(tag, 0) + 1

        if not counts:
            return "No posts yet."

        heap = MaxHeap()
        for tag, count in counts.items():
            heap.insert(count, tag)

        top = sorted(heap.top_k(n), key=lambda item: (-item[0], item[1]))
        lines = ["Top hashtags:"]
        for index, (count, tag) in enumerate(top, start=1):
            lines.append(f"{index}. {tag} – {count}")
        return "\n".join(lines)

    def search_hashtag(self, prefix: str) -> str:
        results = self.trie.autocomplete(normalize_hashtag(prefix))
        if not results:
            return "No matches found."
        return "\n".join(f"{tag} ({freq})" for tag, freq in results[:10])

    def trace_post(self, post_id: int) -> str:
        if post_id not in self.share_roots:
            raise ValueError("post not found")

        root = self.share_roots[post_id]
        levels: list[list[ShareNode]] = []
        queue: list[ShareNode] = [root]

        while queue:
            levels.append(queue)
            next_generation: list[ShareNode] = []
            for node in queue:
                next_generation.extend(node.children)
            queue = next_generation

        total_nodes = sum(len(level) for level in levels)
        reach = total_nodes - 1
        max_depth = len(levels) - 1

        lines = [f"Trace for post #{post_id}"]
        for depth, level in enumerate(levels):
            usernames = ", ".join(f"@{node.username}" for node in level)
            lines.append(f"Generation {depth}: {usernames}")
        lines.append(f"Total reach: {reach}")
        lines.append(f"Max depth: {max_depth}")
        return "\n".join(lines)

    def range_query(self, start_time: str, end_time: str) -> str:
        left = time_to_bucket(start_time)
        right = time_to_bucket(end_time)
        return f"Posts between {start_time} and {end_time}: {self.segment_tree.query(left, right)}"

    def stats(self) -> str:
        unique_tags = {tag for post in self.posts for tag in post.hashtags}
        lines = [
            f"Users: {len(self.users)}",
            f"Posts: {len(self.posts)}",
            f"Follows: {len(self.follows)}",
            f"Shares: {len(self.shares)}",
            f"Hashtags: {len(unique_tags)}",
        ]
        return "\n".join(lines)

    def list_users(self) -> str:
        if not self.users:
            return "No users yet."

        return "\n".join(
            f"@{user.username} | followers={len(self.user_nodes[user.username].followers)} following={len(self.user_nodes[user.username].following)}"
            for user in sorted(self.users, key=lambda item: item.username)
        )

    def help_text(self) -> str:
        return "\n".join(
            [
                "Commands:",
                "  add_user USER [DISPLAY_NAME]",
                "  follow FOLLOWER FOLLOWEE",
                '  post USER "CONTENT" [#tag1 #tag2]',
                "  share POST_ID USER",
                "  feed USER [N]",
                "  trend [N]",
                "  search PREFIX",
                "  trace POST_ID",
                "  range HH:MM HH:MM",
                "  users | stats | undo | redo | save | quit",
            ]
        )

    def _require_arity(self, parts: list[str], expected_min: int, usage: str) -> None:
        if len(parts) < expected_min:
            raise ValueError(f"usage: {usage}")

    def execute(self, command: str) -> str:
        command = command.strip()
        if not command:
            return "Type help to see commands."

        try:
            parts = shlex.split(command)
        except Exception:
            return "Invalid command format."

        if not parts:
            return "Type help to see commands."

        root = parts[0].lower()

        if root in {"quit", "exit"}:
            return "QUIT"
        if root == "help":
            return self.help_text()
        if root == "save":
            self.save()
            return "Saved."
        if root == "undo":
            item = self.history.undo()
            if item is None:
                return "Nothing to undo."
            self._restore(item.before)
            return f"Undid: {item.command}"
        if root == "redo":
            item = self.history.redo()
            if item is None:
                return "Nothing to redo."
            self._restore(item.after)
            return f"Redid: {item.command}"

        try:
            before = self._snapshot()

            match root:
                case "add_user":
                    self._require_arity(parts, 2, "add_user USER [DISPLAY_NAME]")
                    result = self.add_user(parts[1], " ".join(parts[2:]) or None)
                case "follow":
                    self._require_arity(parts, 3, "follow FOLLOWER FOLLOWEE")
                    result = self.follow_user(parts[1], parts[2])
                case "post":
                    self._require_arity(parts, 3, 'post USER "CONTENT" [#tag1 #tag2]')
                    result = self.add_post(parts[1], parts[2], parts[3:])
                case "share":
                    self._require_arity(parts, 3, "share POST_ID USER")
                    result = self.share_post(int(parts[1]), parts[2])
                case "feed":
                    self._require_arity(parts, 2, "feed USER [N]")
                    return self.feed_for_user(parts[1], int(parts[2]) if len(parts) > 2 else 5)
                case "trend":
                    return self.trend_top(int(parts[1]) if len(parts) > 1 else 5)
                case "search":
                    self._require_arity(parts, 2, "search PREFIX")
                    return self.search_hashtag(parts[1])
                case "trace":
                    self._require_arity(parts, 2, "trace POST_ID")
                    return self.trace_post(int(parts[1]))
                case "range":
                    self._require_arity(parts, 3, "range HH:MM HH:MM")
                    return self.range_query(parts[1], parts[2])
                case "users":
                    return self.list_users()
                case "stats":
                    return self.stats()
                case _:
                    return "Unknown command."

            self._commit(command, before)
            return result
        except Exception as exc:
            return f"Error: {exc}"


MENU = """
Pulse Net
  1. Create user      2. Create post     3. Follow user
  4. Share post       5. View feed       6. View trends
  7. Search hashtag   8. Trace post      9. Range query
  S. Stats            U. Undo            R. Redo
  0. Manual command   Q. Quit
"""


def main() -> None:
    engine = PulseNetEngine()
    print("PulseNet started. Type help in manual mode for all commands.")

    while True:
        try:
            print(MENU)
            choice = input("Choose: ").strip().upper()

            match choice:
                case "Q":
                    print("Goodbye!")
                    break
                case "1":
                    username = input("Username: ").strip()
                    display_name = input("Display name (optional): ").strip()
                    cmd = f'add_user {username} "{display_name}"' if display_name else f"add_user {username}"
                case "2":
                    username = input("User: ").strip()
                    content = input("Content: ").strip()
                    tags = input("Extra tags (optional): ").strip()
                    cmd = f'post {username} "{content}"' + (f" {tags}" if tags else "")
                case "3":
                    follower = input("Follower: ").strip()
                    followee = input("Followee: ").strip()
                    cmd = f"follow {follower} {followee}"
                case "4":
                    post_id = input("Post ID: ").strip()
                    who = input("Who is sharing?: ").strip()
                    cmd = f"share {post_id} {who}"
                case "5":
                    user = input("User: ").strip()
                    cmd = f"feed {user} 5"
                case "6":
                    cmd = "trend 5"
                case "7":
                    prefix = input("Prefix: ").strip()
                    cmd = f"search {prefix}"
                case "8":
                    post_id = input("Post ID: ").strip()
                    cmd = f"trace {post_id}"
                case "9":
                    start = input("Start time (HH:MM): ").strip()
                    end = input("End time (HH:MM): ").strip()
                    cmd = f"range {start} {end}"
                case "S":
                    cmd = "stats"
                case "U":
                    cmd = "undo"
                case "R":
                    cmd = "redo"
                case "0":
                    cmd = input("PulseNet> ").strip()
                case _:
                    print("Invalid choice.")
                    continue

            result = engine.execute(cmd)
            if result == "QUIT":
                print("Goodbye!")
                break
            print("\n" + result)
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break


if __name__ == "__main__":
    main()
