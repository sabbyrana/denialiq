from pathlib import Path

p = Path("apply_phase3_patch.py")
s = p.read_text(encoding="utf-8")

old = '''old_panel = \'''                <EvidenceReviewPanel
                  claimNumber={selected.claim_number}
                  denialCode={selected.denial_code || ""}
                />\'''

new = '''old_panel = \'''                <EvidenceReviewPanel
                  claimNumber={selected.claim_number}
  denialCode={selected.denial_code || ""}
                />\''''

if old not in s:
    raise SystemExit("Patch section not found. Script left unchanged.")

s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print("Patch matching corrected.")
