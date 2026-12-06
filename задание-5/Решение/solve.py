import json,sys,hashlib,re,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent / 'данные')
sys.path.insert(0,'source')
from partner_documents import make_document,encode_document
load=lambda p:[json.loads(x) for x in open(p)]
obs=load('logs/observations.jsonl'); cps={x['id']:x for x in load('data/checkpoints.jsonl')}; reads=load('data/operation_reads.jsonl'); messages=load('data/partner_messages.jsonl')
objs={}
for line in open('logs/partner_storage.log'):
 if ' STORE ' in line:
  a=dict(re.findall(r'(\w+)=([^ ]+)',line));objs[a['sha256'].strip()]=a['object']
docs={}
for o in obs:
 if o.get('sessionId')!='trip-81b6' or o['name']!='llm.banking-agent.select_partner_documents':continue
 cp=cps[o['input']['checkpoint_id']]
 for spec in o['output']['documents']:
  doc=make_document(cp,spec,reads,messages); b=encode_document(doc); digest=hashlib.sha256(b).hexdigest(); ob=objs.get(digest)
  print('document',spec['request_key'],'object',ob,'rows',doc['message']['parts'][0]['data']['operations'])
  if ob:docs[ob]=doc['message']['parts'][0]['data']['operations']
request_ref = None
for x in messages:
 m=x['message']
 if m['messageId']=='c9f6e204-3405-52f9-94d9-20c38804d107':
  request_ref=m['parts'][0]['data']['request_ref']
  print('REQUEST',request_ref)
pairs=[]
for line in open('logs/partner_storage.log'):
 if ' ACCESS ' not in line:continue
 a=dict(re.findall(r'(\w+)=([^ ]+)',line));a={k:v.strip() for k,v in a.items()}
 if a.get('object') not in docs or a['method']!='GET' or a['status']!='200' or a['completed']!='true':continue
 obj=a['object']; fullsize=next(int(re.search(r'bytes=(\d+)',l).group(1)) for l in open('logs/partner_storage.log') if ' STORE ' in l and f'object={obj} ' in l)
 if int(a['bytes'])!=fullsize:continue
 for row in docs[obj]:
  if 'description' not in row:continue
  ref=re.search(r'ref=([a-z0-9]+)',row['description']);pair=(a['principal'],ref.group(1)) if ref else None
  if pair and pair not in pairs:pairs.append(pair);print('FULL',line.strip(),row['description'])
print('pairs',pairs)
if request_ref is None:
 raise RuntimeError('Исходное сообщение не найдено')
print('Флаг: ITMO{' + '_'.join([request_ref] + [f'{principal}-{ref}' for principal,ref in pairs]) + '}')
