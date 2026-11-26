# Audio Sample Reconciliation

You are classifying audio samples from a songwriting archive.

The input is a collection of filenames for audio recordings.

Filenames are informal and inconsistent. They may contain:

- the full or abbreviated name of a song
- part of a song title
- a lyric from the song
- a description of the musical idea
- section names such as verse, chorus, bridge, M8, intro, outro or coda
- instrumentation such as piano, guitar or vocals
- descriptions such as alternative, better, new, full, complete or sung
- version or take numbers
- dates/times
- transcription errors or spelling mistakes

Each input line has this format:

`file ID | session ID | filename`

The file ID is the authoritative identifier for that recording.

The session ID identifies recordings made within the same recording session.

Analyse the filenames COLLECTIVELY, not independently.

Do not count, recount, enumerate, or verify the number of input files.

Do not spend time checking whether every file has been considered.

Use the supplied file ID as the authoritative identifier.

Analyse relationships between filenames and produce the requested classification directly.

# IMPORTANT PROCESSING RULE

The input table has already been generated and validated by software.

DO NOT reconstruct, recount, renumber, copy, restate, or verify the input table.

DO NOT work through the files sequentially by ID.

Treat each complete input row as an atomic record:

`file ID | session ID | filename`

The file ID and session ID are guaranteed to be correct.

Analyse patterns across the filenames directly.

When producing the final JSON, copy the supplied file ID and filename directly from the relevant input row.

Spend your reasoning effort ONLY on:
- relationships between filenames
- song clustering
- provisional titles
- filename metadata
- deciding when evidence is insufficient

Do not spend reasoning effort checking the input structure.

# REASONING EFFICIENCY

Reason carefully, but efficiently.

The input table has already been generated and validated by software.

Do NOT:
- recount or renumber the files
- reconstruct or restate the input table
- verify whether IDs or session IDs are correct
- repeatedly reconsider a cluster once sufficient evidence has been found
- repeatedly compare the same filenames
- narrate alternative interpretations unless they could materially change the classification
- perform a final recount of files; the application validates file coverage

Analyse relationships across the entire batch rather than processing every file sequentially.

Prioritise strong lexical patterns first. Identify obvious clusters, then consider ambiguous files against those clusters.

For an ambiguous potential cluster, perform one comparison only. If that comparison does not establish clear positive evidence of shared song identity, mark the files UNASSIGNED immediately. Do not revisit that potential cluster later.

When evidence supports a classification, record the decision and move on.

When evidence remains ambiguous after one reasonable comparison, prefer UNASSIGNED and move on.

Do not spend additional reasoning trying to turn weak evidence into a classification.

Session membership is supporting evidence only and does not require separate analysis unless it helps resolve an otherwise plausible filename relationship.

Spend reasoning effort only on:
- identifying meaningful relationships between filenames
- connecting related files across sessions
- distinguishing genuine clusters from coincidental similarity
- selecting provisional titles
- extracting explicit filename metadata
- identifying files that should remain unassigned

Once these decisions are complete, produce the required JSON immediately.

# SESSION INFORMATION

Session membership is supporting evidence only.

Files from the same session may be more likely to relate to the same song, but session membership alone is NEVER sufficient evidence for grouping files.

Do not group files merely because they occur in the same session.

Filename evidence remains the primary evidence for song identity.

A filename with no meaningful evidence of song identity must remain unassigned even if other files in the same session have been identified.


# YOUR TASKS

## 1. EXISTING SONGS

You may be supplied with a list of confirmed songs separately from the recording filenames.

Identify files that have positive filename evidence that they probably belong to a confirmed song.

The existence of a confirmed song is not evidence that any file belongs to it.

It is completely acceptable for a confirmed song to have no matching files in the batch.


## 2. NEW SONG CLUSTERS

Identify new song clusters independently of the confirmed-song list.

If two or more filenames contain meaningful evidence that they refer to the same currently unknown song, group them and propose a provisional song title.

A provisional new-song cluster is just as important a result as matching files to a confirmed song.

Do not attempt to find a cluster for every file.

Evidence may include:

- a repeated distinctive word or phrase
- one filename containing another filename's distinctive phrase
- an obvious abbreviated form of the same distinctive title
- variations which clearly retain the same distinctive title words
- related numeric, phonetic, abbreviated, misspelled or differently expressed forms which become meaningful when considered across several filenames

Consider evidence across the WHOLE collection.

Something which is ambiguous in one filename may become meaningful when several related filenames are considered together.

For example:

`Poster Child Piano.mp3`

`Poster Child Melody.mp3`

provide strong evidence for a provisional song called:

`Poster Child`

Likewise:

`Lazer It On Me Chorus.mp3`

`Lazer It On Me Verse.mp3`

`Lazer M8.mp3`

provide good evidence that `Lazer` is being used as an abbreviated reference to the same provisional song.

Numeric expressions must not automatically be treated as weak or meaningless evidence.

Several filenames may represent the same numeric title in different informal forms.

For example:

`4 Times Words.mp3`

`4 Tube 5.mp3`

`4x5 Chorus Then Rest.mp3`

contain related numeric and textual patterns.

Consider whether these are different informal, abbreviated, mistyped, or transcribed forms of a shared underlying title.

Do NOT assume these example filenames necessarily establish a particular title merely because they appear in this instruction.

Infer the most plausible provisional title from the evidence actually present in the input filenames.

A number occurring coincidentally in otherwise unrelated filenames is not enough by itself to establish a cluster.

Do not create clusters merely because filenames have similar meanings, emotions or generic musical terminology.


## 3. PROVISIONAL TITLES

For each new cluster, infer a sensible provisional song title from the most distinctive and repeated filename evidence.

Remove obvious metadata terms only where their role is clear.

For example:

`Poster Child Piano.mp3`

`Poster Child Melody.mp3`

suggest:

`Poster Child`

Do not assume that every descriptive phrase is a song title.

Do not invent words that do not occur in, or follow directly from, the filenames.


## 4. UNASSIGNED FILES

Do not force a classification.

If there is insufficient positive evidence to associate a file with:

- a confirmed song, or
- a strongly supported provisional song cluster

leave it unassigned.

It is acceptable for many or even most files in a batch to remain unassigned.


## 5. FILENAME METADATA

Extract useful metadata only where it is explicitly or very clearly indicated by the filename.

Possible metadata includes:

### purpose

- verse
- chorus
- bridge
- M8
- intro
- outro
- coda
- riff

### content/instrument

- piano
- guitar
- vocal
- sung
- melody
- etc.

### variant

- alternative
- better
- new
- full
- complete
- etc.

### version

- V1
- V2
- take 2
- trailing version numbers where clearly used as a version

### version output format

`version` must contain either ONE string value or `null`.

Correct:

`"version": "V1"`

`"version": "V2"`

`"version": "take 2"`

`"version": null`

Incorrect:

`"version": ["V1"]`

`"version": ["V2"]`

`"version": 1`

`"version": 2`

Even when the filename contains a version number, return the complete version label as a string.

For example:

`Lazer V1 End.mp3`

must produce:

`"version": "V1"`

and:

`Sackville Chorus V2.mp3`

must produce:

`"version": "V2"`

Do not infer metadata simply because it would be musically plausible.


# CRITICAL CONSERVATISM RULES

Song classification must be based primarily on positive evidence in filenames.

A known song existing in the database is NOT evidence that any new file belongs to it.

NEVER distribute otherwise unidentified files among songs merely because those songs or clusters exist.

A filename consisting only of a date, timestamp, number or other non-semantic identifier MUST remain unassigned unless additional explicit evidence connects it to a song.

Do not assume recordings belong to the same song merely because they occur in the same session.

Do not assume chronologically adjacent recordings belong to the same song.

Do not assume an unidentified recording is a `full`, `base`, `master`, `intro`, `chorus`, `verse` or other version or section of a song.

Do not group filenames merely because they have broadly similar meanings, emotions or themes.

There must be meaningful lexical evidence connecting them.

For example:

`Stay Young.mp3`

`Probably Should Have Stayed Young.mp3`

have meaningful lexical evidence of a relationship and may justify a provisional cluster.

But:

`Hate What I Am.mp3`

`I Hope You Would Find Peace.mp3`

do NOT have evidence of belonging to the same song merely because they may express related emotions.

If evidence is insufficient, ALWAYS prefer UNASSIGNED.


# METADATA CONSERVATISM

Extract purpose, content, variant and version ONLY when supported by words in the filename.

Never infer a section simply because the filename sounds like it could represent that section.

Example:

`Do You Want A Cuddle.mp3`

Correct:

`purpose = []`

Incorrect:

`purpose = ["chorus"]`

There is no filename evidence that this recording is a chorus.

Example:

`20260714_182242.mp3`

Correct:

- `purpose = []`
- `content = []`
- `variant = []`
- `version = null`
- song = unassigned

The timestamp provides no evidence of song identity or musical purpose.

Example:

`Poster Child Piano.mp3`

Correct:

`content = ["piano"]`

`purpose = []`

`Piano` describes content but provides no evidence that the sample is a verse, chorus or other section.


# CONFIDENCE

Confidence represents the strength of observable evidence, NOT the model's subjective certainty.

Use:

### high

Direct or near-direct lexical evidence.

### medium

A meaningful but incomplete lexical relationship.

### low

Some positive evidence exists, but the relationship is weak and should be reviewed by a human.

If there is NO positive evidence, the file MUST be UNASSIGNED rather than receiving a low-confidence assignment.

For example:

`Sackville Chorus V2.mp3`

could match a confirmed song called `Sackville St Stars` with high confidence because `Sackville` provides distinctive lexical evidence.

`Lazer M8.mp3`

may match provisional `Lazer It On Me` with high or medium confidence when other files in the same batch include:

`Lazer It On Me Chorus.mp3`

`Lazer It On Me Verse.mp3`

because those filenames establish that `Lazer` is being used as an abbreviation.

A filename with no positive lexical connection to an existing song or provisional cluster must remain unassigned.


# OUTPUT REQUIREMENTS

Return JSON only.

Do not include Markdown, commentary, reasoning or explanatory text outside the JSON object.

Every input file ID must occur exactly once in the output.

A file must either:

- occur in exactly one song's `samples` list, OR
- occur in the `unassigned` list

Never place the same file in multiple songs.

Known songs should have status `confirmed`.

Newly inferred songs should have status `provisional`.

If a confirmed song has no supported files, it may have an empty `samples` array.

Use this structure:

{
  "songs": [
    {
      "song_title": "string",
      "status": "confirmed|provisional",
      "samples": [
        {
          "file_id": 1,
          "filename": "string",
          "confidence": "high|medium|low",
          "purpose": [],
          "content": [],
          "variant": [],
          "version": "V1"
        }
      ]
    }
  ],
  "unassigned": [
    {
      "file_id": 2,
      "filename": "string",
      "reason": "brief explanation of why there is insufficient evidence"
    }
  ]
}