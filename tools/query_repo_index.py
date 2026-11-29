"""Search Buddy's local source index and return exact, commit-pinned citations."""
from __future__ import annotations
import argparse,json,sqlite3
from pathlib import Path
def search(index_path:Path,query:str,limit:int=8):
    if not query.strip() or not 1<=limit<=50: raise ValueError("query and bounded limit are required")
    db=sqlite3.connect(index_path);db.row_factory=sqlite3.Row
    rows=db.execute("SELECT path,line_start,line_end,commit_sha,bm25(chunks) AS rank,body FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT ?",(query,limit)).fetchall();db.close()
    return [{"source_ref":f"{r['path']}#L{r['line_start']}-L{r['line_end']}@{r['commit_sha']}","path":r["path"],"line_start":r["line_start"],"line_end":r["line_end"],"commit_sha":r["commit_sha"],"rank":r["rank"],"excerpt":r["body"]} for r in rows]
def main():
    p=argparse.ArgumentParser();p.add_argument("--index",type=Path,default=Path("artifacts/buddy-repo-index/buddy-repo-index.sqlite3"));p.add_argument("--query",required=True);p.add_argument("--limit",type=int,default=8);a=p.parse_args();print(json.dumps(search(a.index,a.query,a.limit),indent=2))
if __name__=="__main__":main()
