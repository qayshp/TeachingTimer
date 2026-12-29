# SPDX-License-Identifier: MPL-2.0
from pathlib import Path
from datetime import datetime,timedelta
import re,json
archives=sorted(Path('analysis').glob('*/volume.log'),reverse=True)
native={}; phone={}
for a in archives:
 t=native if 'Watch-OS' in str(a) else phone
 line_time=None
 for line in a.read_text(errors='replace').splitlines():
  if re.match(r'2026-12-04 \d\d:',line):
   line_time=line[:23]
   if re.search('setVolume to:|Request: Endpoint.setVolume|system volume changed:|MPLogVolume volume:|volumeControlAvailableDidChange',line):
    t.setdefault((line_time,line.split('] ',2)[-1]),line)
  elif line_time and line.startswith('<MRSetVolumeMessage'):
   t.setdefault((line_time,line),line_time+' '+line)
def values(rows,pattern):
 return [(datetime.fromisoformat(k[0]),line) for k,line in sorted(rows.items()) if re.search(pattern,line)]
changes=values(phone,r'system volume changed:')
zeroes=values(native,r'TeachingTimer.*setVolume to: 0\.000000')
events=json.loads(Path('journals/RuntimeDiagnostics.json').read_text())
offset=timedelta(hours=8)
for dt, line in zeroes:
 if not (dt.hour in (14,18,19)): continue
 print('\nZERO',dt)
 for t,l in changes:
  if dt-timedelta(seconds=1)<t<dt+timedelta(seconds=25): print(l[:260])
 print('Watch requests in next 30s')
 data=[l[:230] for t,l in values(native,r'setVolume to:') if dt<=t<=dt+timedelta(seconds=30)]
 print('\n'.join(data[:8]+(['…']+data[-3:] if len(data)>11 else data[8:])))
 for e in events:
  stamp=datetime.fromisoformat(e['timestamp'].replace('Z','')).replace(tzinfo=None)-offset
  if dt-timedelta(seconds=10)<stamp<dt+timedelta(seconds=35) and e['event'] in ('page_selection_changed','volume_focus_call_returned','volume_refresh_requested','runtime_started'):
   print(stamp,e['event'],e['details'].get('selectedPage',''))
print('All phone zero observations:',[str(t) for t,l in changes if re.search(r'changed: 0 \|',l)])
