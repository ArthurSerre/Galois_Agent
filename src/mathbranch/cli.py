import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="mathbranch", description="数学探索分支工作台")
    commands = parser.add_subparsers(dest="command", required=True)
    investigate = commands.add_parser("investigate", help="输入任意数学问题，开始新研究")
    group = investigate.add_mutually_exclusive_group(required=True)
    group.add_argument("--problem")
    group.add_argument("--problem-file", type=Path)
    investigate.add_argument("--backend", choices=["codex", "api"], default="codex")
    investigate.add_argument("--model")
    investigate.add_argument("--steps", type=int, default=12)
    investigate.add_argument("--output", type=Path)
    investigate.add_argument("--planner-timeout", type=int, default=180)
    investigate.add_argument("--tool-timeout", type=int, default=15)
    check = commands.add_parser("verify", help="核对日志并重新计算工具结果")
    check.add_argument("run", type=Path)
    check.add_argument("--hashes-only", action="store_true")
    replay = commands.add_parser("replay", help="逐步展示保存记录；不会伪装成在线模型")
    replay.add_argument("run", type=Path)
    replay.add_argument("--interactive", action="store_true")
    report = commands.add_parser("report", help="从已封存日志生成中文 PDF")
    report.add_argument("run", type=Path)
    report.add_argument("--output", type=Path, default=Path("output/pdf/Galois_Iteration_v1.pdf"))
    serve = commands.add_parser("serve", help="打开本地分支工作台")
    serve.add_argument("--port", type=int, default=8848)
    serve.add_argument("--runs", type=Path, default=Path("runs"))
    serve.add_argument("--backend", choices=["codex", "api"], default="codex")
    serve.add_argument("--model")
    args = parser.parse_args()
    if args.command == "investigate":
        from .engine import run
        from .providers import CodexPlanner, APIPlanner
        problem = args.problem_file.read_text(encoding="utf-8") if args.problem_file else args.problem
        output = args.output or Path("runs") / ("local-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
        planner = (CodexPlanner if args.backend == "codex" else APIPlanner)(args.model, args.planner_timeout)
        root = run(problem, planner, output, args.steps, args.tool_timeout)
        outcome = json.loads((root / "outcome.json").read_text(encoding="utf-8"))
        print(json.dumps({"run": str(root), **outcome}, ensure_ascii=False, indent=2))
        if outcome["status"] == "planner_failed":
            raise SystemExit(1)
    elif args.command == "verify":
        from .engine import verify
        print(json.dumps(verify(args.run, not args.hashes_only), ensure_ascii=False, indent=2))
    elif args.command == "replay":
        from .journal import read, verify_files
        verify_files(args.run)
        print("保存记录回放 | 不启动模型 | 工具可用 verify 命令重算")
        for row in read(args.run):
            print(json.dumps(row, ensure_ascii=False, indent=2))
            if args.interactive:
                input("回车进入下一事件...")
    elif args.command == "report":
        from .report import create_pdf
        create_pdf(args.run, args.output)
        print(args.output.resolve())
    else:
        from .server import serve
        serve(args.port, args.runs, args.backend, args.model)


if __name__ == "__main__":
    main()
