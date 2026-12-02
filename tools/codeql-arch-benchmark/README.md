# Swift CodeQL architecture benchmark

The workflow runs on pushes to the benchmark branch. It compares the existing
universal Release device build with an arm64-only build on the same commit and
Intel runner class. Both jobs trace the complete distribution target with
Xcode 26.6 and run the pinned CodeQL bundle's default Swift queries. Each job
starts on a fresh runner. The Swift job's creation, start and finish timestamps
separate runner wait from execution.

The production scan retains its own Code Scanning results and database. The
benchmark uses a read-only token and disables both Code Scanning uploads. Its
Actions artifacts contain only normalized comparison evidence.

Compare the compiler targets, exact tracked production files, extracted Swift
declarations and call sites, and SARIF rules, findings and diagnostics before
interpreting a timing gain. The AST comparison deduplicates identical source
spans across architecture slices. It measures the code represented in the two
databases and should be read alongside the selected default suite's results.
