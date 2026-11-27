# Journal writer probe

This separate app compiles the production `LandmarkDiagnostics.swift` writer
without modifying it. It writes generated events to a temporary file in its
own container. It accesses neither Teaching Timer's journals nor its sessions.

## Method

- Seed files with 1,000, 5,000, 10,000 and 20,000 synthetic events. The seeded
  file uses the production encoder's ISO 8601 dates, sorted keys and indentation.
- At each size, create a new writer and time its first append, which reads and
  decodes that file before rewriting it. “Cold writer” refers to the writer
  instance. Seeding may leave the file in the OS cache.
- Time three more single-event appends through the same writer. Every sample
  waits for an atomic write to finish. This exercises the immediate-flush path,
  so the production 250 ms batching delay is outside the measurement.
- Record starting and persisted counts, file size and wall-clock milliseconds
  for each flush. Verify the writer reports success after each sample, then
  decode the final file and check row order and cap eviction outside the timed
  intervals. The sample counts grow by one below the cap.

The timings include queue scheduling, filtering, encoding and file writes.
They describe a synthetic workload at that size, with host or Simulator values
reported separately from physical Watch values. They cannot establish battery
cost, main-thread jank, a full class's write frequency or crash durability.

## Build and run

```sh
sh tools/journal-writer-probe/build.sh /private/path/to/simulator-output
sh tools/journal-writer-probe/build.sh /private/path/to/device-output \
  --device /private/path/to/development.mobileprovision SIGNING_IDENTITY
```

The device profile must cover `com.qayshp.TeachingTimer.JournalProbe` and the
target Watch. Use an existing matching Apple Development signing identity.
Both builds leave the SHA-256 of the compiled writer source in `Info.plist`
and sign the resulting standalone app. The script has no device actions.

Install **Journal Probe** separately on an authorized test Watch. Opening it
starts one bounded run per process. Keep it foreground and awake until
**Results saved**. The small report is `Documents/JournalBenchmark.json` in
the probe's container. Use an explicit device identifier for retrieval.

```sh
xcrun devicectl device copy from --device WATCH_IDENTIFIER \
  --domain-type appDataContainer \
  --domain-identifier com.qayshp.TeachingTimer.JournalProbe \
  --source Documents/JournalBenchmark.json --destination /private/path/to/JournalBenchmark.json
```

Verify the expected `runID`, `finishedAt`, four `cases`, and absence of
`failure` before comparing values. Relaunch in a fresh process for another
measurement. The next run replaces the report in that probe's container. Keep
the report and build output local.

To exercise the same workload on the Mac:

```sh
swiftc -O -swift-version 6 -parse-as-library \
  tools/journal-writer-probe/JournalWriterProbe.swift \
  TeachingTimer/LandmarkDiagnostics.swift -o /private/path/to/JournalWriterProbe
/private/path/to/JournalWriterProbe /private/path/to/JournalBenchmark.json
```
