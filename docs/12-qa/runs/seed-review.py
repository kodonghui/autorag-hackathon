"""QA-only fixture: reconstruct the already captured pending review in a *copy*
of this run's v1 DB. Do not point at a live database or any other project's data.
The copied review items/markdown are the real A-submitted snapshot.
"""
import sys,sqlite3,shutil
from pathlib import Path
src=Path(sys.argv[1]); dst=Path(sys.argv[2])
assert src.name=='qa1610-v1.sqlite' and dst.name=='qa1610-review.sqlite'
assert src.parent==dst.parent==Path('/tmp') and not dst.exists()
shutil.copy2(src,dst)
c=sqlite3.connect(dst)
assert c.execute("select status,latest_version from cases where id='case-1'").fetchone()==('approved',1)
review=c.execute("select id,items_json,markdown from reviews where case_id='case-1' and result='approved'").fetchone()
assert review and c.execute('select count(*) from cases').fetchone()[0]==1
# Remove derived approval history from the disposable fixture only, preserving the submitted review snapshot.
c.execute('PRAGMA foreign_keys=ON')
with c:
    c.execute('DELETE FROM ai_calls WHERE answer_id IS NOT NULL')
    c.execute('DELETE FROM inquiries')
    c.execute('DELETE FROM answers')
    c.execute('DELETE FROM notifications')
    c.execute('DELETE FROM packages')
    c.execute('DELETE FROM versions')
    c.execute("DELETE FROM rag_indexes WHERE scope='approved'")
    c.execute("DELETE FROM knowledge_items WHERE version>0")
    c.execute("DELETE FROM audit_logs WHERE action IN ('approve','answer_inquiry','retry_package')")
    c.execute("UPDATE cases SET status='pending',latest_version=NULL")
    c.execute("UPDATE reviews SET result='pending',reason=NULL,decided_at=NULL WHERE id=?",(review[0],))
    c.execute("UPDATE drafts SET status='pending',items_json=?,markdown=?,review_id=?,reject_reason=NULL,based_on_version=NULL",(review[1],review[2],review[0]))
assert not c.execute('PRAGMA foreign_key_check').fetchall()
c.close()
print('QA pending fixture created (no content printed).')
