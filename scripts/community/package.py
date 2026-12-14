"""Create a portable, self-contained end-user release from the checked outputs."""
import json
import re
import zipfile
from pathlib import Path

if __package__:
    from .build import OUT, ROOT
else:
    from build import OUT, ROOT

TARGET = OUT / "GoodMeasure-CommunityEvidence-2026-12.zip"


def main():
    # Keep the review and guide's relative links intact. Only public tables go into the kit.
    files = [
        ROOT / "docs/community_guide.md", ROOT / "docs/community_review.md", ROOT / "docs/wellbeing.md",
        ROOT / "docs/discovery.md",
        *(ROOT / "outputs/wellbeing" / filename for filename in [
            "experiments.csv", "held_out.csv", "outcomes.csv", "feature_catalogue.csv",
            "source_register.csv", "screening.csv", "stability.csv", "discovery_remoteness.csv", "discovery.json"
        ]),
        *(ROOT / "outputs/wellbeing" / filename for filename in [
            "predictions.csv", "validation.csv", "importance.csv", "remoteness.csv", "alignment.csv",
            "manifest.json", "ridge_contributions.csv", "missingness.csv", "permutation_folds.csv"
        ]),
        *(OUT / filename for filename in [
            "CommunityEvidence.html", "community_sa2.csv", "homelessness_sa3.csv",
            "homelessness_lga.csv", "medicare_rates_per_1000_phn.csv",
            "mental_health_rates_per_10000_sa3.csv", "ndis_psychosocial_districts.csv",
            "ndis_participants_2016_boundaries.csv", "audit.json",
            "research_inventory.csv", "raw_reconciliation.csv"
        ])
    ]
    audit = json.loads((OUT/"audit.json").read_text(encoding="utf-8"))
    if not all(f.is_file() for f in files) or audit["rows"]["areas"] != 2454:
        raise ValueError("Run build.py and review.py before packaging")
    for doc in files[:4]:
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            if not link.startswith("https://") and (doc.parent/link).resolve() not in files:
                raise ValueError(f"Missing local documentation link {link}")
    with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("START HERE.txt", (
            "Good Measure | Community evidence | Australia | December 2026\r\n\r\n"
            "Extract this folder, then open outputs/community/CommunityEvidence.html in a browser.\r\n"
            "The HTML file also works on its own. The first profile is a worked example.\r\n"
            "Find your area, explore the map and compare catchments before building your brief.\r\n"
            "Use Executive dashboard to prepare a board paper or choose a submission type below the brief.\r\n"
            "Open Wellbeing & investment for research results and conditional investment scenarios.\r\n"
            "Use the guide in docs for definitions and the review for limitations.\r\n"
            "Read the .md files with a text editor or Markdown viewer.\r\n"
            "See outputs/community for public tables and outputs/wellbeing for research diagnostics.\r\n"
        ))
        for path in files:
            z.write(path, path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(TARGET) as z:
        if z.testzip() or any(z.read(p.relative_to(ROOT).as_posix()) != p.read_bytes() for p in files):
            raise ValueError("Package verification failed")
    print("Verified", TARGET, TARGET.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
