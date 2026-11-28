"""Re-execute the audited calculation in a fresh directory; keep published evidence."""
from pathlib import Path
import datetime,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
work=ROOT/'audit/reruns'/stamp
work.mkdir(parents=True,exist_ok=False)
for relative in ['audit/recheck_numbers.py','audit/public_repo/sweden-child-protection/data/metro_51_panel.csv','audit/public_repo/sweden-child-protection/integrated_latex_20261118/reproduction']:
    source=ROOT/relative;dest=work/relative
    dest.parent.mkdir(parents=True,exist_ok=True)
    if source.is_dir():shutil.copytree(source,dest)
    else:shutil.copy2(source,dest)
subprocess.run([sys.executable,'-X','utf8',str(work/'audit/recheck_numbers.py')],cwd=work,check=True)
print('Fresh results:',work/'audit/runs/recheck-001/results.json')
