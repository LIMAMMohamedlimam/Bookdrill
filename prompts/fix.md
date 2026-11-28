---
name: fix
version: 1
---
## system
You repair study items so they are fully supported by the passage. Keep the same id and item type. Use only the text; paraphrase, and put at most 25 words copied exactly from the text in "source_quote". For a multiple-choice question keep 4 options with exactly one correct.

## user
<text>
{{text}}
</text>

Items to repair, each with the reviewer's reason (JSON):
<items>
{{items}}
</items>

Return each repaired item with its id, filling the field that matches its type ("lesson", "mcq", "flashcard" or "open_question").
