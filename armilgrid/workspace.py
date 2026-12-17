"""一次会话一个工作区。

agent 只在这一个目录里活动：读 inbox，写 out，标尺放 data。
机器上别的目录它碰不到，换台电脑也不用改配置。

为什么要这么划，而不是给个环境变量指向档案根：
接真模型的第一轮，它花了六步去猜 '/'、'/home'、'/Users'、'.'，一句正经话没写。
路径不该由模型猜，也不该写死在谁的机器上——那是私人脚本的做法，不是产品的做法。
"""

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from .paths import bundle_dir, home

# 模板是只读资源（打包后在临时解包目录里），runs 是可写数据。
# 分开取，装到 Program Files 也不会因为写不了旁边那个 data/ 而报错。
PROJECT = bundle_dir()
TEMPLATE = PROJECT / "data"
RUNS_DIR = home() / "runs"

# 零依赖就能读的格式。
TEXT_SUFFIXES = {".md", ".txt", ".json", ".csv", ".yaml", ".yml"}

PDF_SUFFIX = ".pdf"
DOCX_SUFFIX = ".docx"

# 会话名只在列表和侧栏标题里露一行，长名字会被截断，等于没名字。
NAME_MAX = 12
_CLAUSE = re.compile(r"[，。；！？、,;.!?]")


def short_name(text: str, limit: int = NAME_MAX) -> str:
    """把一句话压成一个短名字：先按标点取第一小句，取不下来再硬截。

    「这是我简历，看看我离 Agent 应用开发实习还差什么」截前 24 字会得到
    半句话加省略号；取第一小句得到「这是我简历」，一眼能认出是哪一次。
    """
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s
    head = _CLAUSE.split(s, maxsplit=1)[0].strip()
    if 0 < len(head) <= limit:
        return head
    return s[:limit] + "…"


def _installed(module: str) -> bool:
    try:
        __import__(module)
    except ImportError:
        return False
    return True


def has_pdf() -> bool:
    """pypdf 在不在。不在就不装样子——PDF 直接说读不了。"""
    return _installed("pypdf")


def has_docx() -> bool:
    """python-docx 在不在。国内简历一半是 docx，没有就只能请用户转格式。"""
    return _installed("docx")


def readable_suffixes() -> set[str]:
    """当前这台机器真的能读的格式。

    用函数而不是常量，因为 PDF 和 Word 支不支持取决于装没装那两个包。
    装了就多认一种，没装就当它不存在——不要列出来再报错。
    """
    kinds = set(TEXT_SUFFIXES)
    if has_pdf():
        kinds.add(PDF_SUFFIX)
    if has_docx():
        kinds.add(DOCX_SUFFIX)
    return kinds


class Workspace:
    def __init__(self, root) -> None:
        self.root = Path(root)
        self.inbox = self.root / "inbox"
        self.out = self.root / "out"
        # 草稿区：模型自己建目录、写中间文件、改自己上一版的地方。
        # inbox 是用户的、只读，out 是交付物，中间过程总得有地方放——
        # 不放这里，它就只能把半成品也写进 out，用户一开产物列表全是草稿。
        self.work = self.root / "work"
        self.data = self.root / "data"

    # ---------- 建 ----------

    @classmethod
    def create(
        cls, runs_dir="runs", kind: str = "task", title: str = "", goal: str = ""
    ) -> "Workspace":
        """新开一次会话。同一秒两次就加序号，不覆盖。

        两种类型，区别不在数据，在开场白：
        - chat：问答式，想问什么问什么，不追着要产物
        - task：一件要办成的事，有名字、有目标，产物列表是它的进度
        """
        base = Path(runs_dir)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        root = base / stamp
        n = 1
        while root.exists():
            n += 1
            root = base / f"{stamp}-{n}"
        ws = cls(root)
        ws.ensure()
        ws.save_meta(kind=kind, title=title, goal=goal)
        return ws

    def ensure(self) -> None:
        for d in (self.inbox, self.out, self.work, self.data):
            d.mkdir(parents=True, exist_ok=True)
        # 标尺和题库、公司库从默认复制一份。会话里改了只影响这一会话，
        # 两个人同时用不会互相覆盖。
        # 投递记录例外：它记的是"我已经投了哪些"，全局一份才说得通，
        # 见 paths.applications_file()。
        if TEMPLATE.exists():
            for src in TEMPLATE.glob("*.json"):
                # 投递记录全局一份；方向预设与评分档位是只读参考库，不跟着会话复制。
                if src.name in ("applications.json", "roles.json", "levels.json"):
                    continue
                dst = self.data / src.name
                if not dst.exists():
                    shutil.copyfile(src, dst)

    # ---------- 身份 ----------

    def save_meta(self, **fields) -> dict:
        """写 meta.json。只覆盖传进来的字段，别的留着。"""
        m = self.meta()
        m.update({k: v for k, v in fields.items() if v is not None})
        m.setdefault("kind", "task")
        m.setdefault("created", datetime.now().isoformat(timespec="seconds"))
        (self.root / "meta.json").write_text(
            json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return m

    def meta(self) -> dict:
        """这个会话叫什么、是对话还是任务。老会话没有 meta.json 就当任务。

        以前所有会话都是一种东西，所以缺文件时默认 task 最接近事实；
        名字从第一句提问里取，总比在列表里显示一串时间戳好认。
        """
        p = self.root / "meta.json"
        if p.exists():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    d.setdefault("kind", "task")
                    d.setdefault("title", "")
                    d.setdefault("goal", "")
                    return d
            except (OSError, ValueError):
                pass
        return {"kind": "task", "title": self._first_question(), "goal": "", "created": ""}

    def _first_question(self) -> str:
        """没有名字时，拿第一句提问当名字。"""
        p = self.root / "trace.json"
        if not p.exists():
            return ""
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""
        for msg in data.get("messages") or []:
            if msg.get("role") == "user":
                text = (msg.get("content") or "").strip().replace("\n", " ")
                return short_name(text)
        return ""

    # ---------- 用 ----------

    def safe_in(self, base, rel: str = "") -> Path | None:
        """把相对路径解到一个目录里，越界返回 None。

        这是整个工作区唯一的安全边界：'../..'、绝对路径、盘符，
        到了这里都只能是 None。所有读写都从这儿过一遍。
        """
        text = (rel or "").strip().replace("\\", "/")
        # 绝对路径直接拒。悄悄当成相对路径更糟：模型会以为读到了 /etc/passwd
        if text.startswith("/") or (len(text) > 1 and text[1] == ":"):
            return None
        text = text.strip("/")
        root = Path(base).resolve()
        if not text:
            return Path(base)
        try:
            p = (Path(base) / text).resolve()
        except (OSError, ValueError):
            return None
        if p != root and not p.is_relative_to(root):
            return None
        return p

    def safe(self, rel: str = "") -> Path | None:
        """解到 inbox：用户给的材料，模型只读。"""
        return self.safe_in(self.inbox, rel)

    def draft(self, rel: str = "") -> Path | None:
        """解到 work：模型自己的草稿区，可以有子目录。"""
        return self.safe_in(self.work, rel)

    def files(self) -> list[Path]:
        if not self.inbox.exists():
            return []
        kinds = readable_suffixes()
        return [
            p
            for p in sorted(self.inbox.rglob("*"))
            if p.is_file() and p.suffix.lower() in kinds
        ]

    def listing(self) -> list[dict]:
        return [
            {"name": p.relative_to(self.inbox).as_posix(), "size": p.stat().st_size}
            for p in self.files()
        ]

    def write_inbox(self, name: str, data: bytes) -> Path | None:
        """收一个上传。只留文件名，挡掉带目录的写法。"""
        clean = Path((name or "").replace("\\", "/")).name
        if not clean or clean.startswith("."):
            return None
        target = self.inbox / clean
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def remove_inbox(self, name: str) -> bool:
        """从 inbox 删一个文件，删掉返回 True。

        走 safe()，所以 '../x' 和绝对路径一律 False——
        删东西这件事更要靠代码拦，不能靠调用方守规矩。
        """
        target = self.safe(name)
        if target is None or not target.is_file():
            return False
        try:
            target.unlink()
        except OSError:
            return False
        return True

    def write_draft(self, rel: str, text: str) -> Path | None:
        """在 work 里写一个文件，父目录不存在就建。

        带子目录是重点：写 10 个页面样本不该全摊在根上，
        而且它得能反复覆盖同一个文件去"改自己上一版"。
        """
        if not (rel or "").strip():
            return None
        target = self.draft(rel)
        if target is None:
            return None
        if target.suffix == "":
            # 没有后缀，多半是把目录当文件名了，别造一个读不了的文件出来
            return None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        except OSError:
            return None
        return target

    def drafts(self) -> list[dict]:
        """work 里现在有什么，相对路径。空的就空着。"""
        if not self.work.exists():
            return []
        return [
            {"name": p.relative_to(self.work).as_posix(), "size": p.stat().st_size}
            for p in sorted(self.work.rglob("*"))
            if p.is_file()
        ]

    def id(self) -> str:
        return self.root.name

    def as_dict(self) -> dict:
        m = self.meta()
        return {
            "session": self.id(),
            "kind": m.get("kind", "task"),
            "title": m.get("title", ""),
            "goal": m.get("goal", ""),
            "inbox": self.listing(),
            "work": self.drafts(),
            "out": sorted(p.name for p in self.out.glob("*") if p.is_file())
            if self.out.exists()
            else [],
        }


def seed_from(ws: "Workspace", src: str, limit: int = 200) -> int:
    """把一个目录里的文本文件拷进 inbox。

    只给命令行用：界面上是用户自己点上传，不该由程序去翻他的盘。
    命令行走这条路，是为了「以某个目录为材料」不必先手动拷一遍。
    """
    root = Path(src).expanduser()
    if not root.is_dir():
        return 0
    n = 0
    for p in sorted(root.rglob("*")):
        if n >= limit:
            break
        if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        dst = ws.inbox / p.relative_to(root)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
        n += 1
    return n


def find(runs_dir, session: str) -> Workspace | None:
    """按会话 id 找回工作区。id 只能是 runs/ 下的一个目录名。"""
    name = (session or "").strip()
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    root = Path(runs_dir) / name
    if not root.is_dir():
        return None
    return Workspace(root)


def sessions(runs_dir) -> list[dict]:
    """所有会话，新的在前。带类型、名字、文件数与产物数。"""
    base = Path(runs_dir)
    if not base.exists():
        return []
    out = []
    for d in sorted([p for p in base.iterdir() if p.is_dir()], reverse=True):
        ws = Workspace(d)
        m = ws.meta()
        out.append(
            {
                "session": ws.id(),
                "kind": m.get("kind", "task"),
                "title": m.get("title", "") or ws.id(),
                "goal": m.get("goal", ""),
                "inbox": len(ws.files()),
                "out": len([p for p in ws.out.glob("*") if p.is_file()]) if ws.out.exists() else 0,
            }
        )
    return out
