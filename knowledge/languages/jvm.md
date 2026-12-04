---
language: jvm
name: Java and Kotlin on the JVM
extensions: [".java", ".kt", ".kts"]
exclude: ["build/", "target/", ".gradle/", "out/"]
manifests: [pom.xml, build.gradle, build.gradle.kts, settings.gradle, settings.gradle.kts, libs.versions.toml, gradle.lockfile]
comments:
  line: ["//"]
  doc_line: ["///"]
  block:
    - open: "/*"
      close: "*/"
  doc_block:
    - open: "/**"
      close: "*/"
  doc_stop: '^\*?\s*@[a-zA-Z]'
  max_lines: 2
  doc_max_lines: 2
limits:
  file_lines: 400
  function_lines: 40
functions:
  body: braces
  quotes: ['"']
  start: '^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|protected|private|internal|static|final|abstract|synchronized|native|default|override|open|suspend|inline|operator|infix|tailrec)\s+)*fun\s+(?:<[^>]+>\s+)?(?:[\w.]+\.)?([A-Za-z_]\w*)|^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|protected|private|static|final|abstract|synchronized|native|default)\s+)+(?:<[^>]+>\s+)?[\w$<>\[\],.? ]+?\s+([A-Za-z_$][\w$]*)\s*\('
classes:
  start: '^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|protected|private|internal|static|final|abstract|sealed|open|data|inner|value|enum|annotation)\s+)*(?:class|interface|enum|record|object)\s+([A-Za-z_]\w*)'
duplication:
  min_tokens: 50
dependencies:
  outdated: "if [ -x ./gradlew ]; then ./gradlew -q dependencyUpdates -Drevision=release; else ./mvnw -B -q versions:display-dependency-updates; fi"
  audit: "if [ -x ./gradlew ]; then ./gradlew dependencyCheckAnalyze; else ./mvnw -B org.owasp:dependency-check-maven:check -DfailBuildOnCVSS=7 -DnvdApiKeyEnvironmentVariable=NVD_API_KEY; fi"
---

# JVM profile: Java and Kotlin

## Toolchain

- Gradle: `settings.gradle(.kts)` with `build.gradle(.kts)`. Maven: `pom.xml`. With both, CI names the real one. Kotlin: `src/main/kotlin` or an `org.jetbrains.kotlin.*` plugin. An Android plugin (`com.android.*`) is a different toolchain; stop and say so.
- Run the wrapper only; `gradle/wrapper/gradle-wrapper.properties` and `.mvn/wrapper/maven-wrapper.properties` pin the tool, and a fix never upgrades it.
- JDK: the CI matrix `java-version` wins, then the Gradle toolchain `languageVersion`, `gradle/gradle-daemon-jvm.properties`, Maven `maven.compiler.release` or enforcer `requireJavaVersion`, `.java-version`, `.sdkmanrc`, `.tool-versions`, `mise.toml`. The diff needs nothing above that `--release` or `jvmTarget`.
- Also honour `gradle/libs.versions.toml`, `gradle.properties`, `.mvn/jvm.config`.
- As of 2026-09: Gradle 9 runs on JVM 17+; Error Prone needs JDK 21; Maven 4 is a release candidate, 3.9 is current.

## Commands

Gradle first, Maven second. Pass `--no-scan` where Develocity is applied: a published scan is an outbound act.

Build, test and every bound check:
```
./gradlew build --no-scan
./mvnw -B -ntp verify
```
Run; soak the packaged jar with `java -jar` instead. Multi-module Maven needs `-pl <module>`:
```
./gradlew run
./mvnw -B compile exec:java -Dexec.mainClass=org.example.Main
```
Unit tests, forced to rerun:
```
./gradlew test --rerun
./mvnw -B test
```
One test; the Maven flag stops other modules failing on the filter:
```
./gradlew test --tests 'org.example.FooTest.handlesEmpty'
./mvnw -B test -Dtest='FooTest#handlesEmpty' -Dsurefire.failIfNoSpecifiedTests=false
```
No race detector exists. Loop until failure; jcstress or Lincheck for lock-free code, `-Xcheck:jni` for native. `-Dsurefire.rerunFailingTestsCount` hides flakes; never prove with it.
```
for i in $(seq 200); do ./gradlew test --tests 'FooTest' --rerun -q || break; done
```
Lint: runs whatever Checkstyle, PMD, SpotBugs or detekt the build applies; Maven binds them to `verify`. Error Prone and NullAway run inside `compileJava`.
```
./gradlew check
```
Format check; never apply it to files the fix does not touch:
```
./gradlew spotlessCheck
./mvnw -B spotless:check
```
Typecheck, main and test sources:
```
./gradlew testClasses
./mvnw -B test-compile
```
Coverage: JaCoCo where applied, Kover for Kotlin; the Maven line needs no POM change.
```
./gradlew test jacocoTestReport
./gradlew koverHtmlReport
./mvnw -B org.jacoco:jacoco-maven-plugin:prepare-agent test org.jacoco:jacoco-maven-plugin:report
```
Outdated, print only; Gradle applies `io.github.ben-manes:gradle-versions-plugin` from an init script outside the tree:
```
./gradlew -I ~/versions.init.gradle dependencyUpdates -Drevision=release
./mvnw -B versions:display-dependency-updates versions:display-plugin-updates
```
Audit, OWASP dependency-check; the NVD key stays in the environment, only its name in argv (Maven plugin 9.0.10+):
```
./gradlew dependencyCheckAnalyze
./mvnw -B org.owasp:dependency-check-maven:check -DfailBuildOnCVSS=7 -DnvdApiKeyEnvironmentVariable=NVD_API_KEY
```

## Idioms a maintainer expects

- House style on touched lines only; Spotless `ratchetFrom` still gates whole changed files.
- Throw the narrowest type with its cause; never swallow or log-and-rethrow. After `InterruptedException`, re-set the interrupt flag.
- Kotlin: `require`, `check`, `error`; no `!!`; `runCatching` in suspend code eats `CancellationException`; no `GlobalScope`.
- Closeables in try-with-resources or `use {}`.
- Nullness uses the project's annotations (JSpecify, JSR-305), so Kotlin sees no platform types.
- `src/{main,test}/{java,kotlin}`; package equals directory; one public top-level type per Java file.
- Tests: JUnit Jupiter (6.x needs Java 17), package-private, `*Test` unit, `*IT` Failsafe; the project's assertion library; `@TempDir`; an injected `Clock` or Awaitility, never `Thread.sleep`.
- Smallest visibility: package-private, Kotlin `internal`; never widened for a test.
- Public signatures are binary contracts: add an overload and deprecate. With `api/*.api` dumps run `apiCheck` or `checkKotlinAbi` (`checkLegacyAbi` before Kotlin 2.3.20); japicmp for Java.
- `Optional` only as a return type. SLF4J placeholders; no `System.out` or `printStackTrace`.

## Comments

Java: `//`, `/* */`, `/** */` Javadoc, and `///` Markdown doc lines on JDK 23+. Kotlin: `//`, nesting `/* */`, `/** */` KDoc. A regex misreads `//` inside strings and `"""` blocks, so use a lexer. PMD `category/java/documentation.xml/CommentSize` `maxLines` 2 covers Java blocks; each `//` line counts alone and detekt has no length rule, so `//` runs and Kotlin need a tokeniser skipping string states.

Rule: at most two lines, one where possible; say why. No history (fixed, previously, was), no ticket numbers, no restating the code. Exempt: the enforced license header, and Javadoc tags a Checkstyle rule demands; their summary still fits two lines.

## Size limits

For code the fix adds where upstream is silent; upstream's limits win. Run them out-of-tree on changed files.

- File 400 lines: one public type per file makes length a proxy for responsibility. Checkstyle `FileLength` `max` (default 2000), detekt `LargeClass` (600).
- Method 40 lines: one screen; a longer fix usually hides a refactor. Checkstyle `MethodLength` `max=40`, `countEmpty=false` (150); detekt `LongMethod` (60).
- Parameters 5, constructors 6: same-typed arguments swap silently. Checkstyle `ParameterNumber` `max=5`, `ignoreOverriddenMethods=true` (7), and `max=6` on `tokens=CTOR_DEF`; detekt `LongParameterList` defaults match.
- Nesting 3, cyclomatic 10: deeper branches go untested. Checkstyle `NestedIfDepth`, `NestedForDepth`, `NestedTryDepth`, `CyclomaticComplexity` (10); detekt `NestedBlockDepth`, `CyclomaticComplexMethod` (15).
- Diff 200 main-source lines, one concern: larger fixes come back to be split. Tests, lockfiles and API dumps count apart.

detekt keys: `threshold` in 1.23.8 (stable); `allowedLines`, `allowedDepth` and kin in 2.0 alpha (plugin `dev.detekt`).

## Duplication and bloat

Run CPD before and after; a new clone containing the fix's lines is the fix's to remove. Exit 4 means duplicates; `--language kotlin` for Kotlin.
```
pmd cpd --minimum-tokens 50 --language java --dir src/main/java
./mvnw -B pmd:cpd-check -DminimumTokens=50
```
Before writing a helper, grep the project's util packages, Guava or Commons on the classpath, the JDK and the Kotlin stdlib.

Strip:
- Null checks the types or `@NullMarked` already guarantee; Kotlin checks on non-null types.
- An interface with one `Impl` that nothing mocks or loads by SPI; builders, flags and `@JvmOverloads` no caller varies.
- Catches that only log and rethrow, or wrap in `RuntimeException` without context.
- Hand-written accessors and `equals` where a record or data class fits; any library, Lombok included, the project lacks.
- Kotlin `?.let` on non-null values; `runCatching {}.getOrNull()` hiding failure.
- Tests asserting only `assertNotNull`, `verify(mock)` restating the code, or passing with the fix reverted. Control: revert main sources; the new test must fail.

## Dependencies

- Gradle pins: catalog, `gradle.lockfile` (`--update-locks group:name`), `verification-metadata.xml` (`--write-verification-metadata sha256`, then read the diff). Maven has no lockfile: properties, `dependencyManagement`, imported BOMs. Bump the BOM, not one managed artifact.
- Gradle resolves the highest requested version, Maven the nearest declaration, so a bump can be overridden or downgrade a neighbour. Check `./gradlew dependencyInsight --dependency <name> --configuration runtimeClasspath` or `./mvnw dependency:tree -Dincludes=<group>:<artifact>`.
- Semver is loose here; binary breaks surface at runtime as `NoSuchMethodError`. Breaking: a raised bytecode floor (`UnsupportedClassVersionError`; major 61 is Java 17, 65 is 21), package moves (`javax` to `jakarta`, Jackson 3 to `tools.jackson`), Kotlin metadata an older compiler cannot read, JUnit 5 to 6, a dropped transitive.
- One dependency or BOM per commit; read every release note in the range for removed, breaking, minimum Java.
- Proof: suite on CI's JDKs before and after; one resolved version everywhere; audit before and after; the ABI check unchanged for a library; a short soak for a runtime dependency.

## Soak and load

Soak the jar, not through the build tool; quote `-Xlog`, or zsh globs the `*`:
```
java -Xms1g -Xmx1g -XX:NativeMemoryTracking=summary -XX:+HeapDumpOnOutOfMemoryError '-Xlog:gc*:file=gc.log:time,uptime' -XX:StartFlightRecording=name=soak,maxage=24h -jar app.jar
```
Drive open-model so a stall shows as latency: Gatling `constantUsersPerSec` or k6's `constant-arrival-rate`. Compare every reading with the unpatched build under the same load and duration.

- Heap floor after GC plateaus (`jstat -gcutil <pid> 60s`); if it climbs, diff two `jcmd <pid> GC.class_histogram` an hour apart; each forces a full GC.
- RSS rising over a flat heap is native: `jcmd <pid> VM.native_memory baseline`, later `summary.diff`. A climbing `VM.metaspace` is a class loader leak.
- Threads (`jcmd <pid> Thread.print`; `Thread.dump_to_file -format=json <file>` for virtual, JDK 21+) and handles (`lsof -p <pid> | wc -l`) stay flat.
- GC: `jcmd <pid> JFR.dump name=soak filename=soak.jfr`, then `jfr view gc-pauses` and `memory-leaks-by-class` (JDK 21+; `jfr print --events jdk.GarbageCollection` on 17).
