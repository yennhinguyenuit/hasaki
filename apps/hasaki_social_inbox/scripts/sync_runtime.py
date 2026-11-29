"""Copy only manifest-listed App source; no deletes, git changes or Docker edits."""
from pathlib import Path
import argparse, hashlib, shutil

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--target",required=True)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1];target=Path(args.target).resolve()
    if target==root or target.name!="hasaki_social_inbox":
        raise SystemExit("Target must be a separate hasaki_social_inbox App directory")
    files=[r.strip() for r in (root/"SOURCE_FILES.txt").read_text().splitlines() if r.strip()]
    mismatches=[]
    for rel in files:
        src=(root/rel).resolve();dst=(target/rel).resolve()
        if not src.is_relative_to(root) or not dst.is_relative_to(target):raise SystemExit("Invalid manifest path")
        if not args.check:
            dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        if not dst.is_file() or digest(src)!=digest(dst):mismatches.append(rel)
    print({"files":len(files),"matching":not mismatches,"mismatches":mismatches})
    if mismatches:raise SystemExit(1)
if __name__=="__main__":main()
