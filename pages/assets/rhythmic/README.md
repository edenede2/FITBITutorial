# Rhythmic-analysis tutorial data

These seven files are compact, de-identified examples of the tabular outputs produced by FitbitDash rhythmic analysis. They are intended for documentation previews, not for scientific reanalysis.

The transformations applied to the source outputs were:

- participant identifiers were replaced with `participant_001`, `participant_002`, and `participant_003`; no identifier mapping is stored in this repository;
- each participant's encoded dates were shifted consistently to a synthetic 2024 anchor, including dates embedded in window labels and acrophase datetimes;
- weekday labels were recomputed from the shifted dates;
- source policy identifiers and paths were removed, while the nullable `AvailabilityPolicyId` column was retained to match the current public schema;
- measured values and null patterns were otherwise retained;
- the participant-level examples contain the complete representative run;
- aggregate row-level examples contain two matching windows per participant, and the aggregate summary is recomputed from those retained windows.

The filenames are shortened for the tutorial. The Rhythmic Analysis page lists the parameterized production filename patterns used by FitbitDash.
