# Daily UK law and policy feed

Every evening, at 18:07 and again at 21:17 UK time, this collects new and updated items from official UK sources. It keeps the ones that match your keywords, drops anything on your exclude list and saves the rest to [`feeds/latest.csv`](feeds/latest.csv). New rows are also added to [`feeds/archive.csv`](feeds/archive.csv), which keeps the full history.

## The files

| File | What it's for | Do you edit it? |
|---|---|---|
| `keywords.txt` | Your list of words and phrases | Yes, whenever you like |
| `exclude.txt` | Words and phrases that drop a row | Yes, whenever you like |
| `feeds/latest.csv` | The results, replaced on each run | No |
| `feeds/archive.csv` | Every row ever collected, newest at the bottom | No |
| `collect.py` | The script that does the work | Only the settings at the top |
| `.github/workflows/daily.yml` | The timer | Only to change the time |

## What happens on each run

1. **GitHub starts the job.** It runs on GitHub's computers, so yours can be off.
2. **It fetches the newest items** from these official sources:
   - GOV.UK search API: Home Office, DfT, MoJ, DfE, DHSC, DSIT, Cabinet Office and SIA
   - legislation.gov.uk: new legislation from all UK nations, plus draft statutory instruments
   - UK Parliament Bills API
3. **It keeps recent items:** today and the previous 3 days. That overlap means a late or skipped run rarely loses anything.
4. **It checks your keywords** against each title and official summary. For legislation it also checks the subject heading, and for bills the long title.
5. **It drops excluded rows.** Anything whose title matches `exclude.txt` goes, even if a keyword matched.
6. **It removes duplicates.** If two departments share a page, you get one row naming both.
7. **It saves the results.** `latest.csv` is replaced, and rows not seen before are added to `archive.csv`. On a quiet day `latest.csv` has headings and no rows.

## Change the keywords

1. Open `keywords.txt` on GitHub and click the pencil icon.
2. Add, change or delete lines, one word or phrase per line.
3. Click **Commit changes**. The CSV refreshes within a few minutes.

Capitals and hyphens don't matter. Only whole words match, so put `*` at the end to catch other endings: `terroris*` finds terrorism and terrorist. Lines starting with `#` are notes.

Too much noise? Open the latest run on the **Actions** tab. It lists every row with the keyword that let it in, so you can tighten that keyword or add to the exclude list.

## Change the exclude list

Edit `exclude.txt` the same way, using the same rules. It checks titles only, never summaries. Each run lists the rows it dropped and the phrase responsible, so check there if something you expected is missing.

Phrases match in the order you write them: `appointed chair` won't catch "New chair appointed".

Changing either list doesn't remove rows already in the archive.

## Run it by hand

Go to **Actions**, then **Daily feed collector**, then **Run workflow**. You can change how many days it looks back, which helps after a missed run or a holiday. The next normal run goes back to 3 days.

## What the dates mean

- **GOV.UK:** the last significant update, so older guidance can appear with a new date.
- **Legislation:** the day it was published online, which can be later than the day it was made.
- **Bills:** the day Parliament last changed the record. That could be a new stage or a small admin edit. The `type` column gives the stage the bill has actually reached and the date of its latest sitting, up to yesterday. The stage may still be going on.

## How the archive avoids duplicates

- **GOV.UK and legislation:** one row per web address per date, so a later update to the same page is a new row.
- **Bills:** one row per stage and sitting date, so admin edits don't add rows.

## Opening the CSVs in Excel

Use **Data**, then **From Text/CSV**. If you double-click the file instead, £ signs and apostrophes may look garbled.

Don't save over `archive.csv` from Excel. It can rewrite the dates, and the next run would then add duplicates.

## If a run fails

A red cross on the **Actions** tab means something needs a look. GitHub can email you about it, depending on your notification settings.

Click the failed run. The table shows which source failed. The other sources are still saved, and if every source failed both CSVs are left alone.

- **It failed once:** the site was probably down. Use **Run workflow** to try again.
- **The same source fails for several days:** the site has probably changed its feed, so the script needs a fix. Copy the error message and ask Claude to fix it.

## Other changes

- **Time:** `daily.yml` has two start times. `7 18 * * *` means minute 7, hour 18, every day. Clock changes are handled for you.
- **Departments:** add or remove a line in the list at the top of `collect.py`.

## Good to know

- The start times are targets. GitHub can start timed runs late, sometimes by hours, and occasionally skips one. That is why they are in the evening, to have the feed ready by 06:30 the next morning, and why there are two. The second run refreshes `latest.csv` and never duplicates the archive.
- Anything published after the evening runs appears the next day.
- If you need the CSV and neither run has appeared, press **Run workflow**.
- GitHub can switch off timers in public repositories after 60 days without activity. If that happens, the Actions tab shows a button to turn it back on.
- While this repository is public, anyone can see your keywords, exclude list and results.
- To see an older CSV, open `feeds/latest.csv` and click **History**.
