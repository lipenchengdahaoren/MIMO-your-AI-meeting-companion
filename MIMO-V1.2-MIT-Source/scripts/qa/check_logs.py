from pathlib import Path
import zipfile,json
z=Path('work/fixes-v1.2/app/diagnostics-test.zip')
with zipfile.ZipFile(z) as a:
 names=a.namelist();data='\n'.join(a.read(n).decode('utf-8-sig') for n in names)
 assert all(n=='README.txt' or n.startswith('mimo-') for n in names)
 for private in ['test-key-not-real','下一步怎么安排','hold interruption','replacement 0']:
  assert private not in data,private
 assert 'speech_stop' in data and 'speech_pause' in data and 'ai_response' in data
result=dict(passed=True,export_contains_only_event_logs=True,no_test_key_or_speech_text=True)
Path('work/fixes-v1.2/log-results.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(result)