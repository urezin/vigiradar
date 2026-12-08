// Adds an "exerciseSession" write type to @capgo/capacitor-health so Core10 can
// save a Pilates workout (ExerciseSessionRecord, EXERCISE_TYPE_PILATES) to Health Connect.
// Idempotent: safe to run on every npm install.
const fs = require('fs'), path = require('path');
const base = path.join(__dirname, '..', 'node_modules', '@capgo', 'capacitor-health', 'android', 'src', 'main', 'java', 'app', 'capgo', 'plugin', 'health');
if (!fs.existsSync(base)) { console.log('patch-health: plugin not installed, skipping'); process.exit(0); }
const MARK = '// core10-exercise-session';
function edit(file, fn) {
  const p = path.join(base, file); let s = fs.readFileSync(p, 'utf8');
  if (s.includes(MARK)) { console.log('patch-health: ' + file + ' already patched'); return; }
  const out = fn(s); if (out === s) throw new Error('patch-health: no change in ' + file);
  fs.writeFileSync(p, out); console.log('patch-health: patched ' + file);
}
function rep(s, a, b) { if (!s.includes(a)) throw new Error('patch-health: anchor not found: ' + a); return s.replace(a, b); }
edit('HealthDataType.kt', s => {
  if (!s.includes('import androidx.health.connect.client.records.ExerciseSessionRecord'))
    s = rep(s, 'import androidx.health.connect.client.records.MindfulnessSessionRecord', 'import androidx.health.connect.client.records.ExerciseSessionRecord\nimport androidx.health.connect.client.records.MindfulnessSessionRecord');
  return rep(s, '    MINDFULNESS("mindfulness", MindfulnessSessionRecord::class, "minute"),', '    MINDFULNESS("mindfulness", MindfulnessSessionRecord::class, "minute"),\n    ' + MARK + '\n    EXERCISE_SESSION("exerciseSession", ExerciseSessionRecord::class, "minute"),');
});
edit('HealthManager.kt', s => {
  s = rep(s, '            HealthDataType.MINDFULNESS -> readRecords(client, MindfulnessSessionRecord::class, startTime, endTime, limit) { record ->',
`            ${MARK}
            HealthDataType.EXERCISE_SESSION -> readRecords(client, ExerciseSessionRecord::class, startTime, endTime, limit) { record ->
                val minutes = Duration.between(record.startTime, record.endTime).toMinutes().toDouble()
                val payload = createSamplePayload(dataType, record.startTime, record.endTime, minutes, record.metadata)
                samples.add(record.startTime to payload)
            }
            HealthDataType.MINDFULNESS -> readRecords(client, MindfulnessSessionRecord::class, startTime, endTime, limit) { record ->`);
  s = rep(s, '            HealthDataType.MINDFULNESS -> {\n                val record = MindfulnessSessionRecord(',
`            HealthDataType.EXERCISE_SESSION -> {
                val record = ExerciseSessionRecord(
                    startTime = startTime,
                    startZoneOffset = zoneOffset(startTime),
                    endTime = endTime,
                    endZoneOffset = zoneOffset(endTime),
                    metadata = recordMetadata,
                    exerciseType = ExerciseSessionRecord.EXERCISE_TYPE_PILATES,
                    title = metadata?.get("title")
                )
                client.insertRecords(listOf(record))
            }
            HealthDataType.MINDFULNESS -> {
                val record = MindfulnessSessionRecord(`);
  return s;
});
