import sys
from pathlib import Path

# Ensure src is on python path
src_dir = Path(__file__).parent / 'src'
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from longman_to_anki.cli import run_pipeline

if __name__ == '__main__':
    words_csv, log_csv = run_pipeline()
    print(f'Pipeline completed successfully!')
    print(f'Words CSV: {words_csv}')
    print(f'Log CSV:   {log_csv}')
