import re
import shutil
from pathlib import Path

lib = Path(r"C:\Users\shrir\pcb-skills-library")
patch_file = lib / "skr-tek-pcb-workflow" / "references" / "fencing-14-skills.md"
text = patch_file.read_text(encoding="utf-8")

pattern = re.compile(
    r"^###\s+\d+\.\s+`([^`]+)`[^\r\n]*\r?\n```yaml\r?\n(---\r?\n.*?\r?\n---)\r?\n```",
    re.MULTILINE | re.DOTALL,
)

for rel, new_fm in pattern.findall(text):
    target = lib / rel
    if not target.exists():
        print(f"[SKIP]   Not found: {rel}")
        continue

    shutil.copy2(target, target.with_suffix(".md.bak"))
    content = target.read_text(encoding="utf-8-sig")
    match = re.match(r"\A---\r?\n.*?\r?\n---", content, re.DOTALL)
    updated = (new_fm.strip() + content[match.end():]) if match else (new_fm.strip() + "\n\n" + content)
    target.write_text(updated, encoding="utf-8", newline="\n")
    print(f"[FENCED] {rel}")