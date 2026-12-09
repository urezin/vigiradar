// Health Connect setup for the generated Android project:
// - minSdk 26 (Health Connect requirement)
// - keep only the permissions Core10 uses (write exercise, write active calories);
//   the plugin declares dozens of read/write scopes that Play would ask us to justify.
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..', 'android');
const vg = path.join(root, 'variables.gradle');
let v = fs.readFileSync(vg, 'utf8');
v = v.replace(/minSdkVersion\s*=\s*(\d+)/, (m, n) => +n < 26 ? 'minSdkVersion = 26' : m);
fs.writeFileSync(vg, v);
const mf = path.join(root, 'app', 'src', 'main', 'AndroidManifest.xml');
let m = fs.readFileSync(mf, 'utf8');
if (!m.includes('xmlns:tools')) m = m.replace('<manifest ', '<manifest xmlns:tools="http://schemas.android.com/tools" ');
const pluginMf = fs.readFileSync(path.join(__dirname, '..', 'node_modules', '@capgo', 'capacitor-health', 'android', 'src', 'main', 'AndroidManifest.xml'), 'utf8');
const keep = new Set(['WRITE_EXERCISE', 'WRITE_ACTIVE_CALORIES_BURNED']);
const all = [...pluginMf.matchAll(/android\.permission\.health\.([A-Z_]+)/g)].map(x => x[1]);
// merged in from libraries below the plugin (not in its own manifest)
all.push('READ_VO2_MAX', 'WRITE_VO2_MAX');
let add = '';
for (const p of new Set(all)) if (!keep.has(p)) add += `    <uses-permission android:name="android.permission.health.${p}" tools:node="remove"/>\n`;
for (const p of keep) if (!m.includes('android.permission.health.' + p + '"')) add += `    <uses-permission android:name="android.permission.health.${p}"/>\n`;
if (!m.includes('core10-health')) m = m.replace('</manifest>', '    <!-- core10-health -->\n' + add + '</manifest>');
fs.writeFileSync(mf, m);
console.log('android-health: minSdk>=26, kept ' + [...keep].join(', ') + ', removed ' + (new Set(all).size - [...keep].filter(k => all.includes(k)).length) + ' unused health permissions');
