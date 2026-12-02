"""Build the offline checkpoint replay from the CLI walkthrough."""
from html import escape
import json
from pathlib import Path
from string import Template
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def result_panel(name, receipt, advice):
    fields = escape(json.dumps(receipt, indent=2), quote=False)
    changed = ', '.join(receipt['changed_files']) or 'None'
    return f'''<section class="result {name}" aria-label="Resume result">
  <div class="section-label">02 / Assistant B resumes</div>
  <div class="status-line"><h2>{escape(receipt['status'])}</h2><code>exit {receipt['exit_code']}</code></div>
  <p>{escape(advice)}</p>
  <p class="files">Changed files <code>{escape(changed)}</code></p>
  <details><summary>Inspect result JSON</summary><pre id="receipt-{name}">{fields}</pre></details>
</section>'''


def main():
    result = subprocess.run([sys.executable, '-B', 'examples/checkpoint_walkthrough.py', '--json'],
                            cwd=ROOT, check=True, capture_output=True, encoding='utf-8')
    data = json.loads(result.stdout)
    edit = data['edit']
    template = Template((ROOT / 'docs/checkpoint.template').read_text(encoding='utf-8'))
    page = template.substitute(
        file=escape(edit['file']), setting=escape(edit['setting']), old=edit['old'], new=edit['new'],
        summary=escape(data['saved_summary']), next_step=escape(data['next_step']),
        before=result_panel('before', data['before'], 'The saved file still matches. Continue with the next step.'),
        after=result_panel('after', data['after'],
                           f"Re-read {edit['file']} before using the old retry count in the guide."),
    )
    (ROOT / 'checkpoint.html').write_bytes(page.encode('utf-8'))


if __name__ == '__main__':
    main()
