# Secret Santa

Draw one recipient per giver. Everyone receives one gift, and each assignment
excludes the giver and everyone in their family.

## Run a draw

With Poetry 2 and Python 3.10 or later installed, run:

```sh
poetry install
cp people.example.csv people.csv
```

Edit `people.csv` with your participants. Use the same family label for relatives
and leave the family field blank for someone entering alone. Names must be unique.
A draw needs at least two people, and each family needs at least as many people
outside it as inside it.

```sh
poetry run secret-santa people.csv --out cards
```

Send each giver the PNG bearing their name. Scanning the code reveals their
recipient's name as plain text. The command prints only the card count and folder.
For names that need another typeface, supply `--font /path/to/font.ttf`.

Each invocation makes a fresh draw. Choose a new output folder to draw again.
To reveal a fresh draw in the terminal, run `poetry run secret-santa people.csv --text`.
