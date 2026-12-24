"""Domestic fallback uses the current ShellCrash table, after explicit routing."""
import ipaddress,json,os,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'payload/starts'
class CNFallback(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.c=self.p/'C';self.w=self.p/'work'
  (self.c/'starts').mkdir(parents=True);(self.c/'configs').mkdir();self.w.mkdir()
  validator=SOURCE/'rules_validate.awk'
  if not validator.exists():validator=ROOT.parents[1]/'shared/lib/rules_validate.awk'
  for name in ['cn_fallback.awk','resource_health.sh']:(self.c/'starts'/name).write_bytes((SOURCE/name).read_bytes())
  (self.c/'starts/rules_validate.awk').write_bytes(validator.read_bytes())
  self.table=(ROOT/'examples/cn_ip.default.txt').read_bytes();(self.c/'configs/cn_ip.txt').write_bytes(self.table)
  self.mem=self.p/'meminfo';self.mem.write_text('MemAvailable: 20000 kB\n')
  self.helper=self.p/'helper';self.helper.write_text((SOURCE/'cn_fallback.sh').read_text().replace('/proc/meminfo',str(self.mem)))
  self.env={**os.environ,'C':str(self.c),'CRASHDIR':str(self.c),'SC_CN_WORK':str(self.w)}
  self.config={'dns':{'fixture':'local'},'outbounds':[{'type':'direct','tag':'direct'},{'type':'selector','tag':'proxy-main','outbounds':['node']},{'type':'anytls','tag':'node','server':'fixture.test','server_port':443,'password':'fixture'}], 'route':{'rules':[{'clash_mode':'Global','outbound':'proxy-main'},{'domain_suffix':['cn.fixture'],'outbound':'node'},{'rule_set':['geoip-cn'],'outbound':'direct'}],'final':'proxy-main','rule_set':[{'type':'inline','tag':'geoip-cn','rules':[{'ip_cidr':['223.5.5.0/24']}]}]}}
 def tearDown(self):self.tmp.cleanup()
 def run_prepare(self,obj=None):
  obj=obj or self.config;self.infile=self.p/'input';self.out=self.p/'output'
  self.infile.write_text('{\n'+',\n'.join(json.dumps(k)+':'+json.dumps(v,separators=(',',':'),ensure_ascii=False) for k,v in obj.items())+'\n}\n')
  return subprocess.run(['sh','-c','. "'+str(self.helper)+'"; cn_fallback_prepare "'+str(self.infile)+'" "'+str(self.out)+'"'],env=self.env,capture_output=True,text=True,timeout=10)
 def result(self):return json.loads(self.out.read_text())
 def test_current_domestic_table_covers_gap_and_keeps_explicit_rule_order(self):
  self.assertEqual(self.run_prepare().returncode,0)
  o=self.result();self.assertEqual(o['dns'],self.config['dns']);self.assertEqual(o['outbounds'],self.config['outbounds'])
  self.assertEqual(o['route']['rules'][:-2],self.config['route']['rules']);self.assertEqual(o['route']['final'],'proxy-main')
  self.assertEqual(o['route']['rules'][-2],{'rule_set':['cn'],'outbound':'direct'})
  f=o['route']['rules'][-1];self.assertEqual(f,{'rule_set':['panel-cn-ip'],'outbound':'direct'})
  rows=json.loads((self.w/'cn-ip.json').read_text())['rules'][0]['ip_cidr'];target=ipaddress.ip_address('8.153.13.81')
  self.assertTrue(any(target in ipaddress.ip_network(n) for n in rows));self.assertFalse(any(ipaddress.ip_address('8.8.8.8') in ipaddress.ip_network(n) for n in rows))
 def test_fallback_precedes_only_default_match_and_is_idempotent(self):
  terminal={'action':'route','outbound':'proxy-main'};self.config['route']['rules'].append(terminal)
  self.assertEqual(self.run_prepare().returncode,0);o=self.result();self.assertEqual(o['route']['rules'][-1],terminal);self.assertEqual(o['route']['rules'][-2]['rule_set'],['panel-cn-ip']);self.assertEqual(o['route']['rules'][-3]['rule_set'],['cn'])
  self.assertEqual(self.run_prepare(o).returncode,0);self.assertEqual(self.result(),o)
 def test_rule_set_first_field_and_nested_strings_do_not_confuse_scanner(self):
  r=self.config['route'];self.config['route']={'rule_set':r['rule_set'],'final':r['final'],'rules':r['rules']}
  self.config['outbounds'][1]['tag']='proxy-main 字符串 { [ \\"rules\\"';self.config['outbounds'][0]['extra']='fixture'
  self.assertEqual(self.run_prepare().returncode,0);self.assertEqual(len(self.result()['route']['rule_set']),3)
 def test_no_resource_array_adds_one_without_changing_final(self):
  del self.config['route']['rule_set'];self.config['route']['rules']=[]
  self.assertEqual(self.run_prepare().returncode,0);self.assertEqual(len(self.result()['route']['rule_set']),2);self.assertEqual(self.result()['route']['final'],'proxy-main')
 def test_invalid_table_settings_and_reserved_collision_preserve_previous_files(self):
  self.assertEqual(self.run_prepare().returncode,0);before=self.out.read_bytes();asset=(self.w/'cn-ip.json').read_bytes()
  (self.c/'configs/cn_ip.txt').write_bytes(self.table+b'8.153.13.81/13\n');self.assertNotEqual(self.run_prepare().returncode,0)
  (self.c/'configs/cn_ip.txt').write_bytes(self.table);(self.c/'configs/memory.conf').write_text('warning_mb=24\nprotect_mb=20\ncleanup_mb=0\n');self.assertNotEqual(self.run_prepare().returncode,0)
  (self.c/'configs/memory.conf').unlink();self.config['route']['rule_set'].append({'type':'inline','tag':'panel-cn-ip','rules':[]});self.assertNotEqual(self.run_prepare().returncode,0)
  self.assertEqual(self.out.read_bytes(),before);self.assertEqual((self.w/'cn-ip.json').read_bytes(),asset)

 def test_quoted_tokens_across_chunk_boundaries_preserve_profile(self):
  value='节点'+('x'*2049)+'"\\[]{}'
  self.config['outbounds'][-1]['password']=value
  self.config['outbounds'][-1]['tag']=value
  self.assertEqual(self.run_prepare().returncode,0)
  self.assertEqual(self.result()['outbounds'],self.config['outbounds'])

 def test_native_duplicate_cn_rulesets_fold_when_direct_only(self):
  self.config['route']['rule_set']=[
   {'type':'local','tag':'geosite-cn','path':'/tmp/ShellCrash/ruleset/native-aaa.srs'},
   {'type':'local','tag':'geoip-cn','path':'/tmp/ShellCrash/ruleset/native-bbb.srs'},
   {'type':'local','tag':'streaming','path':'/tmp/ShellCrash/ruleset/native-ccc.srs'},
  ]
  self.config['route']['rules']=[
   {'rule_set':['geosite-cn','geoip-cn'],'outbound':'direct'},
   {'rule_set':['streaming'],'outbound':'proxy-main'},
  ]
  self.assertEqual(self.run_prepare().returncode,0)
  o=self.result()
  tags=[rs['tag'] for rs in o['route']['rule_set']]
  self.assertEqual(tags,['streaming','cn','panel-cn-ip'])
  self.assertEqual(o['route']['rules'][0],{'rule_set':['cn','panel-cn-ip'],'outbound':'direct'})
  self.assertEqual(o['route']['rules'][1],{'rule_set':['streaming'],'outbound':'proxy-main'})

 def test_native_cn_ruleset_preserved_when_used_by_nondirect_rule(self):
  self.config['route']['rule_set']=[
   {'type':'local','tag':'geosite-cn','path':'/tmp/ShellCrash/ruleset/native-aaa.srs'},
  ]
  self.config['route']['rules']=[
   {'rule_set':['geosite-cn'],'outbound':'proxy-main'},
  ]
  self.assertEqual(self.run_prepare().returncode,0)
  o=self.result()
  tags=[rs['tag'] for rs in o['route']['rule_set']]
  self.assertIn('geosite-cn',tags)
  self.assertEqual(o['route']['rules'][0],{'rule_set':['geosite-cn'],'outbound':'proxy-main'})

 def test_binary_srs_compilation_caches_and_falls_back_on_error(self):
  compiler=self.p/'fake-core'
  compiler.write_text('#!/bin/sh\n[ "$1" = rule-set ] && [ "$2" = compile ] && [ "$3" = --output ] && printf "SRSBIN" > "$4"\n')
  compiler.chmod(0o755)
  self.env['SC_RULE_COMPILER']=str(compiler)
  self.assertEqual(self.run_prepare().returncode,0)
  o=self.result()
  panel_rs=[rs for rs in o['route']['rule_set'] if rs['tag']=='panel-cn-ip'][0]
  self.assertEqual(panel_rs['format'],'binary')
  self.assertTrue(panel_rs['path'].endswith('cn-ip.srs'))
  self.assertTrue((self.c/'configs/cn-ip.srs').is_file())
  # Cached binary works even if compiler is removed
  compiler.unlink()
  self.assertEqual(self.run_prepare().returncode,0)
  o2=self.result()
  panel_rs2=[rs for rs in o2['route']['rule_set'] if rs['tag']=='panel-cn-ip'][0]
  self.assertEqual(panel_rs2['format'],'binary')
  # Invalidated cache without compiler cleanly falls back to source json
  (self.c/'configs/cn-ip.srs').unlink()
  self.assertEqual(self.run_prepare().returncode,0)
  o3=self.result()
  panel_rs3=[rs for rs in o3['route']['rule_set'] if rs['tag']=='panel-cn-ip'][0]
  self.assertEqual(panel_rs3['format'],'source')
  self.assertTrue(panel_rs3['path'].endswith('cn-ip.json'))
