# Daily UK law and policy feed

Every weekday at 06:30 UK time, this collects new and updated items from official UK sources. It keeps the ones that match your keywords and saves them to [`feeds/latest.csv`](feeds/latest.csv).

## The files

| File | What it's for | Do you edit it? |
|---|---|---|
| `keywords.txt` | Your list of words and phrases | Yes, whenever you like |
| `feeds/latest.csv` | The results, replaced on each run | No |
| `collect.py` | The script that does the work | Only the settings at the top |
| `.github/workflows/daily.yml` | The timer | Only to change the time |

## What happens on each run

1. **GitHub starts the job.** It runs on GitHub's computers, so yours can be off.
2. **It fetches the newest items** from these official sources:
   - GOV.UK search API: Home Office, DfT, MoJ, DfE, DHSC, DSIT, Cabinet Office and SIA
   - legislation.gov.uk: new legislation from all UK nations, plus draft statutory instruments
   - UK Parliament Bills API
3. **It keeps recent items:** today and the previous 3 days. Monday's run covers Friday and the weekend.
4. **It checks your keywords** against each title and official summary. For legislation it also checks the subject heading, and for bills the long title.
5. **It removes duplicates.** If two departments share a page, you get one row naming both.
6. **It saves the CSV.** On a quiet day the file has headings and no rows.

## Change the keywords

1. Open `keywords.txt` on GitHub and click the pencil icon.
2. Add, change or delete lines, one word or phrase per line.
3. Click **Commit changes**. The CSV refreshes within a few minutes.

Capitals and hyphens don't matter. Only whole words match, so put `*` at the end to catch other endings: `terroris*` finds terrorism and terrorist. Lines starting with `#` are notes.

Too much noise? Open the latest run on the **Actions** tab. It lists every row with the keyword that let it in, so you can see which one to tighten.

## Run it by hand

Go to **Actions**, then **Daily feed collector**, then **Run workflow**. You can change how many days it looks back, which helps after a missed run or a holiday. The next normal run goes back to 3 days.

## What the dates mean

- **GOV.UK:** the last significant update, so older guidance can appear with a new date.
- **Legislation:** the day it was published online, which can be later than the day it was made.
- **Bills:** the day Parliament last changed the record. That could be a new stage or a small admin edit.

## If a run fails

A red cross on the **Actions** tab means something needs a look. GitHub can email you about it, depending on your notification settings.

Click the failed run. The table shows which source failed. The other sources are still saved, and if every source failed the old CSV is left alone.

- **It failed once:** the site was probably down. Use **Run workflow** to try again.
- **The same source fails for several days:** the site has probably changed its feed, so the script needs a fix. Copy the error message and ask Claude to fix it.

## Other changes

- **Time:** in `daily.yml`, `30 6 * * 1-5` means minute 30, hour 6, Monday to Friday. Clock changes are handled for you.
- **Departments:** add or remove a line in the list at the top of `collect.py`.

## Good to know

- 06:30 is a target. GitHub sometimes starts late and occasionally skips a run.
- GitHub can switch off timers in public repositories after 60 days without activity. If that happens, the Actions tab shows a button to turn it back on.
- While this repository is public, anyone can see your keywords and results.
- To see an older CSV, open `feeds/latest.csv` and click **History**.
