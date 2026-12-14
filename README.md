# Mental Wellbeing by Geography

Good Measure brings together Australian evidence on mental health, disability, housing, community support and service use.

## Start here for community work

Open [CommunityEvidence.html](outputs/community/CommunityEvidence.html) in a browser. Download the HTML file first if viewing the repository online. It works offline with no installation. The first screen shows an example.

The [community ZIP](outputs/community/GoodMeasure-CommunityEvidence-2026-12.zip) also includes the flat files, review and guide.

1. Search for a local area or region, or paste 2021 SA2 codes. **View area** replaces the selection. **Add** combines whole areas after replacing the initial example.
2. Explore the map and save a PNG. Open **Compare areas** to pin up to four catchments alongside the current area and check how peers were chosen. Choose a topic and reference area. Read the dates and populations before using a comparison.
3. Choose three indicators for a planning, reporting, funding or advocacy brief. Add de-identified local evidence and save the text or print the profile. Save before changing catchments or closing the page.
4. Check the **Executive dashboard** for population change, access, peer differences and evidence gaps. Prepare a board paper or a funding or advocacy submission. Preview the draft and download an editable Word document.
5. Use **Separate regional evidence** for published council homelessness counts, NDIS participation on 2016 boundaries, psychosocial disability participants and providers by service district, SA3 mental health activity and annual Medicare figures by health network.

Read the [community guide and data dictionary](docs/community_guide.md) and [review findings](docs/community_review.md) before publication. The [community dataset](outputs/community/community_sa2.csv) contains 2,454 geographic SA2s, including areas missing from the mental health model.

## Research project

The December v02 model uses ten Census predictors and holds out whole Primary Health Networks. [Validation results](outputs/validation/spatial_validation.csv) document variation in calibration. The model investigates associations with ABS estimates. Keep predictions, coefficient rankings and median classifications out of local priority and funding decisions.

## Reproducibility

The [community guide](docs/community_guide.md) covers the standalone build, tests and packaging. See the [research runbook](docs/methodology/how_to_run_full_logistic_regression.md) to reproduce the two base R analyses or rebuild the regional tables. The June research checkpoint is historical. Run the December workflows for current results.

Community downloads and the compact R input are ordinary Git files. A full data rebuild needs the indicated Git LFS sources. The reviewed workspace included additional historical and intermediate data outside the distribution.
