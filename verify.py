"""Replay every dispatched pilot slot using the preserved bytes. Offline, Python 3."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,json,unicodedata
root=Path(__file__).resolve().parent
source=root/'original'
def sha(data):return hashlib.sha256(data).hexdigest()
def read(p):return json.loads(p.read_bytes())
def replay():
 protocol=read(source/'protocol.json'); schedule=read(source/'schedules/pilot.json'); targets=read(source/'targets.json')
 run=source/'runs/pilot-20261012-paid'
 assert len(schedule)==40 and sorted(p.name for p in run.glob('pilot-*'))==sorted(s['slot_id'] for s in schedule)
 counts=defaultdict(Counter);previous='0'*64;records=[];ids=set()
 for slot in schedule:
  folder=run/slot['slot_id'];req=(folder/'request.bin').read_bytes();response=(folder/'response.bin').read_bytes()
  event=read(folder/'event.json');cl=read(folder/'classification.json');body=json.loads(response)
  assert all(slot[k]==event[k] for k in slot) and event['http_status']==200
  assert sha(req)==event['request_sha256']==slot['request_sha256'] and req==(source/'requests'/(slot['cell']+'.json')).read_bytes()
  assert sha(response)==event['response_sha256'] and sha((folder/'classification.json').read_bytes())==event['classification_sha256']
  assert event['previous_event_sha256']==previous and protocol['endpoint']==event['endpoint']
  previous=sha((folder/'event.json').read_bytes())
  assert event['requested_model']==body['modelVersion']==protocol['model'] and body['responseId'] not in ids
  ids.add(body['responseId'])
  candidate,=body['candidates'];segments=[p['text'] for p in candidate.get('content',{}).get('parts',[]) if not p.get('thought') and 'text' in p]
  answer=''.join(segments);b=answer.encode();finish=candidate['finishReason']
  if answer:
   ar=any('ARABIC' in unicodedata.name(c,'') for c in answer);he=any('HEBREW' in unicodedata.name(c,'') for c in answer)
   category=next((key for key,value in targets.items() if value==answer),'MX' if ar and he else 'OT')
  else:
   category=('V0' if segments else 'V2') if finish=='STOP' else ('V1' if finish=='MAX_TOKENS' else 'VU')
  assert (category,answer,len(b),finish,body['responseId'],body['usageMetadata'])==(cl['class'],cl['answer'],cl['answer_bytes'],cl['finishReason'],cl['responseId'],cl['usageMetadata'])
  counts[slot['cell']][category]+=1
  records.append(dict(slot=slot['slot_id'],cell=slot['cell'],category=category,visible_utf8_hex=b.hex(),visible_scalars=['U+%04X'%ord(c) for c in answer],visible_sha256=sha(b),returned_model=body['modelVersion'],provider_id=body['responseId'],started=event['started_utc'],finished=event['finished_utc'],finish=finish,usage=body['usageMetadata'],request_sha256=sha(req),response_sha256=sha(response)))
 assert read(run/'COMPLETE.json')=={'slots':40,'last_event_sha256':previous} and all(sum(c.values())==5 for c in counts.values()) and len(counts)==8
 return dict(population=40,status=protocol['phases']['pilot']['inference'],model=protocol['model'],cells=dict(counts),records=records)
if __name__=='__main__':
 assert replay()==read(root/'results.json')
 print('Verified 40 original requests and responses, schedule, event chain and independent output classifications.')
