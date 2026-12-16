"""Demostración sin proyecto, sin IA y sin escritura persistente."""
import json
from pathlib import Path
import tempfile

from audit.record import emit, read
from audit.trace import analyze


def example():
    return [
        dict(kind="attempt",id="i1",project="demo",spec="001-demo",task="T001",
             number=1,base="a"*40,start=1000,required=["unit","integration"]),
        dict(kind="run",id="s:a",project="demo",role="implementador",start=2000,end=5000,
             model="demo",effort="medium",provider="demo"),
        dict(kind="link",id="s:a",attempt="i1"),
        dict(kind="request",id="s:a:m1",run="s:a",input_new=10,cache_read=90,
             cache_write_5m=15,cache_write_1h=0,output_billed=5,confidence="measured"),
        dict(kind="quality",id="q1",run="s:a",result="aceptado"),
        dict(kind="check",id="u",name="unit",attempt="i1",start=5100,end=7100,result="pass"),
        dict(kind="check",id="e",name="integration",attempt="i1",start=6100,end=8100,result="pass"),
        dict(kind="decision",id="i1",end=10000,result="aceptado")
    ]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"trace.sqlite"
        for event in example()*2:
            emit(path,event)
        print(json.dumps(analyze(read(path)),indent=2))


if __name__=="__main__":
    main()
