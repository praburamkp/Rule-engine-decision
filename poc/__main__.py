import sys

from poc.evaluate import main
from poc.performance_report import write_performance_artifacts

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--approve" in argv:
        sys.exit(main())
    if "--performance" in argv:
        paths = write_performance_artifacts()
        print(f"Wrote {paths['markdown']}")
        print(f"Wrote {paths['html']}")
        print(f"Wrote {paths['json']}")
        all_pass = all(
            suite["summary"]["passed"] == suite["summary"]["total"]
            for suite in paths["report"]["suites"]
        )
        sys.exit(0 if all_pass else 1)
    sys.exit(main())
