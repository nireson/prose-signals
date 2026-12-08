# The signals, for editors

Each signal is a pattern that AI-text detectors weigh and that careful human writers also produce. A flag tells you where to reread, not who wrote the piece. Every example below is quoted from a text that ships with this repo; the sample name is in brackets.

## Sentence rhythm

Most people write a mix of short and long sentences without thinking about it. Model drafts tend to settle into one comfortable length, sentence after sentence. The tool flags a text whose sentence lengths vary little, and highlights the most even stretch with a bar in the margin.

> The fort, perched on the eastern tip of the island, stood as a bulwark against the fury of the sea. While civilian homes were washed away in seconds, the sturdy masonry of the military installation held firm. The soldiers within maintained their posts with disciplined courage, using the fort's structure to shelter families who sought refuge from the rising waters.

That's part of a five-sentence stretch where every sentence runs about 20 words (`evening-star-1900-galveston-qwen`, model output).

## Sentence openers

This flags the same first word several sentences in a row, or one kind of opening (a connector like "Moreover", an "-ing" phrase) used for most sentences. Starting with the subject ("The council...") is normal English, so that alone never raises the level.

> I bought a small bottle of laudanum from a discreet apothecary on Christopher Street [...]. I spent hours practicing my speech in the mirror [...]. I rehearsed the stories of nightmares that plagued me [...].

Three "I" openers in a row, plus a run of three "He" later in the same draft (`bly-1887-ten-days-qwen`, model output). One run of a common word is only highlighted; two runs raise the level.

## Stock phrases

These are connectors and set phrases that editors and detector vendors associate with model drafts: "Furthermore", "it's important to note", "a testament to", "serves as a reminder". The built-in list is short on purpose. You can add your own house list, and that's where most of the value is for a particular publication.

> It is a testament to the endurance of American institutions that while the city lay in ruins, the line remained drawn at the fort.

(`evening-star-1900-galveston-qwen`, model output.) Human writers use these too: the NOAA release says "Additionally" and "ultimately" (`noaa-2021-hurricane-season`).

## Passive voice

This counts sentences built as "was held" or "were dispatched" rather than "the officials held". Style guides discourage heavy passive, and it's often named as a machine tell. But government writing, science writing and older newspaper prose use it by convention.

> A conference of the officials was held with the result that orders were dispatched for the immediate shipment to Galveston of 855 tents and 50,000 rations.

(`evening-star-1900-galveston`, human, 1900.) That's a false positive, covered below.

## Predictability (optional)

This scores how predictable each sentence is to a small language model (GPT-2). Very predictable sentences are one thing detectors look for. It's off by default, needs a 500 MB download, and isn't part of the shipped results, so I have no measured example from the samples to show here. Treat it as the weakest of the five.

## A worked example: the 1900 story

The web page opens on a real news story from the Washington Evening Star, Sept. 11, 1900 (Library of Congress, Chronicling America). One signal stands out: passive voice, high, on 9 of 26 sentences.

Here's how I'd handle that as an editor:

1. **Read the flagged sentences.** "A conference of the officials was held." "These stores and supplies are divided between St. Louis and San Antonio." "This dispatch was undoubtedly mangled in transmission."
2. **Ask whether the actor matters.** In a wire-style government story the actor is often unknown ("was mangled in transmission") or beside the point ("was held"). The passive is doing its job.
3. **Check the other signals.** Rhythm is low (variation score 0.59, well mixed). Stock phrases: one "Consequently". Nothing else lines up.
4. **Dismiss the flag.** A writer who filed this today would be right to push back if a detector score were used against them. The flag earned a reread and nothing more.

Compare the model draft on the same topic (`evening-star-1900-galveston-qwen`). It is also high on passive, but rhythm is medium and it has three stock phrases. Several patterns lining up in one place is worth a closer look; any one alone isn't.

For the full list of thresholds, see [signals.md](signals.md).
