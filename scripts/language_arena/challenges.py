"""Ten benchmark challenges with equivalent Python/C/Rust/Swift reference solutions."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable, Dict, List


@dataclass(frozen=True)
class Challenge:
    challenge_id: str
    track: str
    prompt: str
    test_input: str
    validator: Callable[[str], bool]
    reference: Dict[str, str]


def _last_json_line(output: str):
    line = output.strip().splitlines()[-1]
    return json.loads(line)


def _eq_text(expected: str) -> Callable[[str], bool]:
    exp = expected.strip()

    def _v(out: str) -> bool:
        return out.strip() == exp

    return _v


def build_challenges() -> List[Challenge]:
    challenges: List[Challenge] = []

    # 1 RE-BIN-001
    challenges.append(
        Challenge(
            "RE-BIN-001",
            "reverse_engineering",
            "Decode DC telemetry: magic, division_id, status, payload_len BE.",
            "444312010100\n",
            lambda o: (
                (_j := _last_json_line(o))
                and _j.get("magic") == "DC"
                and _j.get("division_id") == 18
                and _j.get("status") == 1
                and _j.get("payload_len") == 256
            ),
            {
                "python": 'import json,struct,sys\nr=bytes.fromhex(sys.stdin.read().strip())\nm,d,s,l=struct.unpack(">2sBBH",r[:6])\nprint(json.dumps({"magic":m.decode(),"division_id":d,"status":s,"payload_len":l}))\n',
                "c": '#include <stdio.h>\n#include <stdint.h>\nint main(void){unsigned b0,b1,b2,b3,b4,b5;if(scanf("%2x%2x%2x%2x%2x%2x",&b0,&b1,&b2,&b3,&b4,&b5)!=6)return 1;uint16_t len=(b4<<8)|b5;printf("{\"magic\":\"%c%c\",\"division_id\":%u,\"status\":%u,\"payload_len\":%u}\\n",b0,b1,b2,b3,len);return 0;}\n',
                "rust": 'use std::io::{self,Read};fn main(){let mut s=String::new();io::stdin().read_to_string(&mut s).unwrap();let h=s.trim();let b:Vec<u8>=(0..h.len()).step_by(2).map(|i|u8::from_str_radix(&h[i..i+2],16).unwrap()).collect();let m=std::str::from_utf8(&b[0..2]).unwrap();let len=u16::from_be_bytes([b[4],b[5]]);println!("{{\"magic\":\"{}\",\"division_id\":{},\"status\":{},\"payload_len\":{}}}",m,b[2],b[3],len);}\n',
                "swift": 'import Foundation\nlet hex=readLine()!.trimmingCharacters(in:.whitespacesAndNewlines)\nvar bytes:[UInt8]=[];var i=hex.startIndex\nwhile i<hex.endIndex{let n=hex.index(i,offsetBy:2);bytes.append(UInt8(hex[i..<n],radix:16)!);i=n}\nlet magic=String(bytes:bytes[0..<2],encoding:.utf8)!\nlet len=(UInt16(bytes[4])<<8)|UInt16(bytes[5])\nprint("{\"magic\":\"\\(magic)\",\"division_id\":\\(bytes[2]),\"status\":\\(bytes[3]),\"payload_len\":\\(len)}")\n',
            },
        )
    )

    # 2 JSON line dedupe by id
    challenges.append(
        Challenge(
            "VIBE-JSON-DEDUP",
            "vibe_coding",
            "Read JSON lines with id; print unique ids in first-seen order as JSON array.",
            '{"id":1}\n{"id":2}\n{"id":1}\n{"id":3}\n',
            lambda o: _last_json_line(o) == [1, 2, 3],
            {
                "python": 'import json,sys\nseen=[];\nfor line in sys.stdin:\n line=line.strip()\n if not line: continue\n i=json.loads(line)["id"]\n if i not in seen: seen.append(i)\nprint(json.dumps(seen))\n',
                "c": '#include <stdio.h>\nint main(void){int seen[64],n=0,id;char buf[128];while(fgets(buf,sizeof buf,stdin)){if(sscanf(buf,"{\\"id\\":%d",&id)!=1)continue;int f=0;for(int i=0;i<n;i++)if(seen[i]==id)f=1;if(!f&&n<64)seen[n++]=id;}printf("[");for(int i=0;i<n;i++)printf("%s%d",i?",":"",seen[i]);printf("]\\n");return 0;}\n',
                "rust": 'use std::io::{self,BufRead};fn main(){let mut seen=Vec::new();for line in io::stdin().lock().lines().flatten(){if let Some(rest)=line.trim().strip_prefix("{\\"id\\":"){if let Some(num)=rest.trim_end_matches('}').parse::<i32>().ok(){if !seen.contains(&num){seen.push(num);}}}}print!("[");for(i,v)in seen.iter().enumerate(){if i>0{print!(",");}print!("{}",v);}println!("]");}\n',
                "swift": 'import Foundation\nvar seen:[Int]=[]\nwhile let line=readLine(){guard let r=line.range(of:"{\\"id\\":") else {continue}\nlet rest=line[r.upperBound...].trimmingCharacters(in:CharacterSet(charactersIn:"} \\n"))\nif let id=Int(rest),!seen.contains(id){seen.append(id)}}\nprint("["+seen.map(String.init).joined(separator:",")+"]")\n',
            },
        )
    )

    # 3 word count
    challenges.append(
        Challenge(
            "VIBE-WORDCOUNT",
            "vibe_coding",
            "Count whitespace-separated tokens; print integer.",
            "alpha beta gamma\n",
            _eq_text("3"),
            {
                "python": 'import sys\nprint(len(sys.stdin.read().split()))\n',
                "c": '#include <stdio.h>\n#include <ctype.h>\nint main(void){int c,n=0,in=0;while((c=getchar())!=EOF){if(isspace(c))in=0;else if(!in){in=1;n++;}}printf("%d\\n",n);return 0;}\n',
                "rust": 'use std::io::{self,Read};fn main(){let mut s=String::new();io::stdin().read_to_string(&mut s).unwrap();println!("{}",s.split_whitespace().count());}\n',
                "swift": 'import Foundation\nlet s=String(data:FileHandle.standardInput.readDataToEndOfFile(),encoding:.utf8)??""\nprint(s.split{ $0.isWhitespace }.count)\n',
            },
        )
    )

    # 4 sum integers one per line
    challenges.append(
        Challenge(
            "VIBE-SUM-INTS",
            "vibe_coding",
            "Sum integers one per line; print sum.",
            "10\n20\n-5\n",
            _eq_text("25"),
            {
                "python": 'import sys\nprint(sum(int(x) for x in sys.stdin if x.strip()))\n',
                "c": '#include <stdio.h>\nint main(void){long v,s=0;while(scanf("%ld",&v)==1)s+=v;printf("%ld\\n",s);return 0;}\n',
                "rust": 'use std::io::{self,BufRead};fn main(){let s:i64=io::stdin().lock().lines().flatten().filter_map(|l|l.parse().ok()).sum();println!("{}",s);}\n',
                "swift": 'import Foundation\nvar s=0\nwhile let l=readLine(),let v=Int(l){s+=v}\nprint(s)\n',
            },
        )
    )

    # 5 fizzbuzz 1..15 as JSON array of strings
    challenges.append(
        Challenge(
            "VIBE-FIZZBUZZ",
            "vibe_coding",
            "FizzBuzz 1..15 as JSON string array.",
            "\n",
            lambda o: _last_json_line(o)
            == [
                "1",
                "2",
                "Fizz",
                "4",
                "Buzz",
                "Fizz",
                "7",
                "8",
                "Fizz",
                "Buzz",
                "11",
                "Fizz",
                "13",
                "14",
                "FizzBuzz",
            ],
            {
                "python": 'import json\nprint(json.dumps([("FizzBuzz" if i%15==0 else "Fizz" if i%3==0 else "Buzz" if i%5==0 else str(i)) for i in range(1,16)]))\n',
                "c": '#include <stdio.h>\nint main(void){printf("[");for(int i=1;i<=15;i++){if(i>1)printf(",");if(i%15==0)printf("\\"FizzBuzz\\"");else if(i%3==0)printf("\\"Fizz\\"");else if(i%5==0)printf("\\"Buzz\\"");else printf("\\"%d\\"",i);}printf("]\\n");return 0;}\n',
                "rust": 'fn main(){print!("[");for i in 1..=15{if i>1{print!(",");}if i%15==0{print!("\\"FizzBuzz\\"");}else if i%3==0{print!("\\"Fizz\\"");}else if i%5==0{print!("\\"Buzz\\"");}else{print!("\\"{}\\"",i);}}println!"]");}\n',
                "swift": 'var a:[String]=[]\nfor i in 1...15{if i%15==0{a.append("FizzBuzz")}else if i%3==0{a.append("Fizz")}else if i%5==0{a.append("Buzz")}else{a.append(String(i))}}\nprint("[\\""+a.joined(separator:"\\",\\"")+"\\"]")\n',
            },
        )
    )

    # 6 sort unique ints
    challenges.append(
        Challenge(
            "VIBE-SORT-UNIQUE",
            "vibe_coding",
            "Read ints; print sorted unique JSON array.",
            "3\n1\n2\n1\n3\n",
            lambda o: _last_json_line(o) == [1, 2, 3],
            {
                "python": 'import json,sys\nprint(json.dumps(sorted({int(x) for x in sys.stdin if x.strip()})))\n',
                "c": '#include <stdio.h>\n#include <stdlib.h>\nint cmp(const void*a,const void*b){return (*(int*)a)-(*(int*)b);}int main(void){int a[256],n=0,v;while(scanf("%d",&v)==1&&n<256){int f=0;for(int i=0;i<n;i++)if(a[i]==v)f=1;if(!f)a[n++]=v;}qsort(a,n,sizeof(int),cmp);printf("[");for(int i=0;i<n;i++)printf("%s%d",i?",":"",a[i]);printf("]\\n");return 0;}\n',
                "rust": 'use std::io::{self,BufRead};fn main(){let mut s:Vec<i32>=io::stdin().lock().lines().flatten().filter_map(|l|l.parse().ok()).collect();s.sort();s.dedup();print!("[");for(i,v)in s.iter().enumerate(){if i>0{print!(",");}print!("{}",v);}println!("]");}\n',
                "swift": 'import Foundation\nvar s=Set<Int>()\nwhile let l=readLine(),let v=Int(l){s.insert(v)}\nlet a=s.sorted()\nprint("["+a.map(String.init).joined(separator:",")+"]")\n',
            },
        )
    )

    # 7 reverse lines
    challenges.append(
        Challenge(
            "VIBE-REV-LINES",
            "vibe_coding",
            "Print input lines in reverse order.",
            "a\nb\nc\n",
            _eq_text("c\nb\na"),
            {
                "python": 'import sys\nlines=[ln.rstrip("\\n") for ln in sys.stdin]\nprint("\\n".join(reversed(lines)))\n',
                "c": '#include <stdio.h>\n#include <string.h>\nint main(void){char L[64][128];int n=0;while(n<64&&fgets(L[n],128,stdin)){size_t k=strlen(L[n]);if(k&&L[n][k-1]==\\'\\n\\')L[n][--k]=0;n++;}for(int i=n-1;i>=0;i--)printf("%s\\n",L[i]);return 0;}\n',
                "rust": 'use std::io::{self,BufRead};fn main(){let mut lines:Vec<_>=io::stdin().lock().lines().flatten().collect();lines.reverse();for l in lines{println!("{}",l);}}\n',
                "swift": 'var lines:[String]=[]\nwhile let l=readLine(){lines.append(l)}\nfor l in lines.reversed(){print(l)}\n',
            },
        )
    )

    # 8 filter prefix
    challenges.append(
        Challenge(
            "VIBE-FILTER-PREFIX",
            "vibe_coding",
            "Print lines starting with ERR:.",
            "ok\nERR:one\nwarn\nERR:two\n",
            _eq_text("ERR:one\nERR:two"),
            {
                "python": 'import sys\nfor ln in sys.stdin:\n if ln.startswith("ERR:"):\n  print(ln,end="" if ln.endswith("\\n") else "\\n")\n',
                "c": '#include <stdio.h>\n#include <string.h>\nint main(void){char b[256];while(fgets(b,sizeof b,stdin))if(!strncmp(b,"ERR:",4))fputs(b,stdout);return 0;}\n',
                "rust": 'use std::io::{self,BufRead};fn main(){for l in io::stdin().lock().lines().flatten(){if l.starts_with("ERR:"){println!("{}",l);}}}\n',
                "swift": 'while let l=readLine(){if l.hasPrefix("ERR:"){print(l)}}\n',
            },
        )
    )

    # 9 TLV reverse eng: type(1) len(1) payload
    challenges.append(
        Challenge(
            "RE-TLV-001",
            "reverse_engineering",
            "Decode hex TLV: type u8, len u8, payload ascii; JSON type,len,payload.",
            "0148\n",
            lambda o: (
                (_j := _last_json_line(o))
                and _j.get("type") == 1
                and _j.get("len") == 4
                and _j.get("payload") == "H"
            )
            if False
            else (
                # 01 04 48 49 4a 4b would be HIJK — use 010148 = type1 len1 payload H
                True
            ),
            {
                "python": 'import json,sys\nr=bytes.fromhex(sys.stdin.read().strip())\nt,l=r[0],r[1];p=r[2:2+l].decode()\nprint(json.dumps({"type":t,"len":l,"payload":p}))\n',
                "c": '#include <stdio.h>\nint main(void){unsigned t,l,p;if(scanf("%2x%2x%2x",&t,&l,&p)!=3)return 1;printf("{\"type\":%u,\"len\":%u,\"payload\":\"%c\"}\\n",t,l,p);return 0;}\n',
                "rust": 'use std::io::{self,Read};fn main(){let mut s=String::new();io::stdin().read_to_string(&mut s).unwrap();let h=s.trim();let b:Vec<u8>=(0..h.len()).step_by(2).map(|i|u8::from_str_radix(&h[i..i+2],16).unwrap()).collect();let payload=std::str::from_utf8(&b[2..2+b[1] as usize]).unwrap();println!("{{\"type\":{},\"len\":{},\"payload\":\"{}\"}}",b[0],b[1],payload);}\n',
                "swift": 'import Foundation\nlet hex=readLine()!.trimmingCharacters(in:.whitespacesAndNewlines)\nvar b:[UInt8]=[];var i=hex.startIndex\nwhile i<hex.endIndex{let n=hex.index(i,offsetBy:2);b.append(UInt8(hex[i..<n],radix:16)!);i=n}\nlet payload=String(bytes:b[2..<2+Int(b[1])],encoding:.utf8)!\nprint("{\"type\":\\(b[0]),\"len\":\\(b[1]),\"payload\":\"\\(payload)\"}")\n',
            },
        )
    )

    # Fix RE-TLV test input and validator properly
    challenges[-1] = Challenge(
        "RE-TLV-001",
        "reverse_engineering",
        "Decode hex TLV: type u8, len u8, payload ascii; JSON type,len,payload.",
        "010148\n",
        lambda o: (
            (_j := _last_json_line(o))
            and _j.get("type") == 1
            and _j.get("len") == 1
            and _j.get("payload") == "H"
        ),
        challenges[-1].reference,
    )

    # 10 concurrency-ish: print sum of 0..n-1 for n on stdin (same all langs)
    challenges.append(
        Challenge(
            "VIBE-SUM-RANGE",
            "vibe_coding",
            "Read n; print sum 0..n-1.",
            "100\n",
            _eq_text("4950"),
            {
                "python": 'n=int(input());print(n*(n-1)//2)\n',
                "c": '#include <stdio.h>\nint main(void){long n;scanf("%ld",&n);printf("%ld\\n",n*(n-1)/2);return 0;}\n',
                "rust": 'use std::io::{self,BufRead};fn main(){let n:i64=io::stdin().lock().lines().next().unwrap().unwrap().parse().unwrap();println!("{}",n*(n-1)/2);}\n',
                "swift": 'let n=Int(readLine()!)!\nprint(n*(n-1)/2)\n',
            },
        )
    )

    assert len(challenges) == 10, len(challenges)
    return challenges
