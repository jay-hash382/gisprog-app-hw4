"""以環境變數中的金鑰核對 repo；只輸出結果，不印金鑰或 patch。"""
import os
import subprocess
import sys
from pathlib import Path


def main():
    root=Path(subprocess.check_output(["git","rev-parse","--show-toplevel"],text=True).strip())
    missing=[k for k in ("TDX_CLIENT_ID","TDX_CLIENT_SECRET") if not os.environ.get(k)]
    if missing:
        print("尚無法精確查核：缺少環境變數 " + ", ".join(missing))
        return 2
    files=subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z"]).decode().split("\0")
    found=False
    for name in ("TDX_CLIENT_ID","TDX_CLIENT_SECRET"):
        value=os.environ[name]
        if len(value)<8:
            print(name+" 長度不足，請確認設定");return 2
        hits=[]
        for file in files:
            p=root/file
            if file and p.is_file() and value.encode() in p.read_bytes(): hits.append(file)
        commits=subprocess.check_output(["git","log","--all","--format=%H","-S",value[:8],"--","."],text=True).splitlines()
        print(f"{name}：目前檔案命中 {len(hits)}；歷史前8碼命中 {len(commits)} 個 commit")
        # 不印 patch；命中時只提供檔名與 commit id。
        for file in hits: print("檔案：",file)
        for commit in commits: print("commit：",commit)
        found |= bool(hits or commits)
    if found:
        print("請先撤銷並更換金鑰；只刪除目前檔案不會清除 Git 歷史。")
    else:
        print("本次精確查核未命中；請保留執行時間與結果。")
    return 1 if found else 0

if __name__=="__main__":sys.exit(main())
