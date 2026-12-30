# Greyhound racing analysis

Greyhound data and statistics for Great Britain, Australia and Ireland, from your own terminal. Read the races once, then ask as often as you like: who the best dogs are, how one dog has run, what a time at one track is worth at another, what each trap is worth, and what a change of distance does.

```bash
pip install git+https://github.com/GreyhoundAPI/greyhound-analysis
greyhound-analysis read --region GB
greyhound-analysis traps Romford
```

| Command | What it answers |
|---|---|
| [`tracks`](#tracks) | Which tracks and distances are run, by how many dogs, and in what time are they won? |
| [`dog`](#one-dog) | How has this dog run, and what is it rated? |
| [`ratings`](#ratings) | Which are the best dogs running now, by which dogs they beat? |
| [`times`](#times-between-tracks) | What is a time at one track worth at the others? |
| [`traps`](#traps) | What is each trap worth, beside an even draw? |
| [`distance`](#a-change-of-distance) | Does a longer or shorter race suit a dog better? |

The results come from [GreyhoundAPI](https://greyhoundapi.com). The tool is plain Python with nothing to install beside it. Where it draws a conclusion, it says how sure it is, and what could be luck.

[Website](https://greyhoundapi.com) · [Documentation](https://greyhoundapi.com/documentation) · [Get a key](https://greyhoundapi.com/account) · [Plans](https://greyhoundapi.com/pricing) · [Support](https://greyhoundapi.com/support)

## Contents

- [Quick start](#quick-start)
- [Tracks](#tracks)
- [One dog](#one-dog)
- [Ratings](#ratings)
- [Times between tracks](#times-between-tracks)
- [Traps](#traps)
- [A change of distance](#a-change-of-distance)
- [What the races show](#what-the-races-show)
- [Choices](#choices)
- [Use it in your own code](#use-it-in-your-own-code)
- [The API call it makes](#the-api-call-it-makes)
- [Questions](#questions)

## Quick start

1. Get a [key](https://greyhoundapi.com/account), and set it as `GREYHOUNDAPI_KEY`, or paste it when asked. It is not kept. Past results need a [paid plan](https://greyhoundapi.com/pricing).
2. Read the last year of races into a file:

```bash
greyhound-analysis read --region GB
```

3. Ask. Nothing below calls the API again:

```bash
greyhound-analysis ratings
greyhound-analysis times 28.90 "Monmore 480"
greyhound-analysis distance
```

Run `read` again whenever you like. It only asks for the days the file does not hold yet. A run that is cut off goes on from where it was.

Python 3.9 or newer.

## Tracks

```bash
greyhound-analysis tracks
greyhound-analysis tracks Nottingham
```

Every track and distance with its races and dogs, the time it is usually won in, and the best winning time in the file. The busiest come first.

## One dog

```bash
greyhound-analysis dog "Name of a dog"
```

Its races, wins and places, its rating, its best time at each track and distance, and its last ten races. When two dogs share the name, it takes the one that ran last, and says so.

## Ratings

```bash
greyhound-analysis ratings --top 50
greyhound-analysis ratings --track Romford
greyhound-analysis ratings --test
```

Each dog's rating moves after every race, by which dogs it finished in front of and how good those were. 1500 is the average dog. One with 100 points more is in front 64 times in a hundred when the two meet, and with 200 points more 76 times.

- **A new dog** begins where the dogs it is put in with stand, since races are graded.
- **The trap** is allowed for, so a dog is not praised for a good draw.
- **A dog that falls** is behind every dog that got round.

`--test` judges the ratings on the last quarter of the days, which had no part in choosing how far they move. Of two dogs that met, how often was the higher one in front? Beside it stand simpler ways: the last race, the last five, all races, and the best of a dog's last three times there.

## Times between tracks

```bash
greyhound-analysis times 28.90 "Monmore 480"
greyhound-analysis times 28.90 "Monmore 480" "Nottingham 500"
greyhound-analysis times --test
```

Metres a second cannot compare two tracks, since each has its own bends, run-up and sand. This works it out from **the dogs that ran at both**. Each dog is only set beside its own other races, so a track where good dogs race is not mistaken for a fast one. Rain and sand that make a whole evening slow are allowed for.

The range says where the true figure for the average dog probably lies. `--test` shows how far off it was for single dogs.

## Traps

```bash
greyhound-analysis traps
greyhound-analysis traps Romford
greyhound-analysis traps "Romford 400"
```

How often each trap won, beside what an even draw gives. With hundreds of traps to look at, some always stand out by luck. So one is marked `clear` only when the gap is too large for the best of them all to be luck, **and** it points the same way in the earlier and the later half of the races.

In Great Britain a dog that runs wide is given an outside trap. So the figure is about the trap and the dogs that are put in it, not the trap alone.

## A change of distance

```bash
greyhound-analysis distance
greyhound-analysis distance --track Romford
```

Dogs are often moved after a bad spell, and bad spells end by themselves. So a plain look at before and after makes almost any move look clever. This prints that plain look, and beside it the fair one: a race after a move is set beside **the same dog's later races**, which had no part in the choice.

## What the races show

Both countries were read on 27 December 2026: a year of Great Britain, with 46,354 races of 12,373 greyhounds, and nine months of Australia from 31 March, with 32,956 races of 15,435.

**The ratings say far more in Australia than in Great Britain.** They were tested on the last quarter of the days, which had no part in choosing how they move:

| Of two dogs that met, the better one was in front | Great Britain | Australia |
|---|---|---|
| By the ratings | 56.1% | 64.8% |
| By all races so far | 54.4% | 61.9% |
| By the last five races | 53.5% | 59.1% |
| By the last race | 53.5% | 56.3% |
| The highest rated dog won | 23.4% | 34.2% |
| A name from a hat wins | 18.5% | 15.3% |

- **British races are graded**, so dogs of much the same speed meet, and little is left to tell them apart.
- **Times are as good as ratings in Great Britain.** Where both dogs had run at the track and distance before, the best of their last three times there was right 55.7% of the time and the ratings 55.8%. That is no difference. In Australia the ratings were ahead, 64.8% to 61.9%.
- **The chances came true in Australia.** Dogs given 74% were in front 75% of the time, and those given 84%, 85%. In Great Britain they were a little too sure in the middle: 64% came out at 61%.

**A time can be carried to another track to within about 0.3 seconds.** For a dog's first race at a track, `times` was 0.31 seconds off in Great Britain and 0.27 in Australia. Its own speed in metres a second was 0.73 and 0.45 off, and simply taking the usual time there 0.39 and 0.33. So 24.82 seconds at Romford over 400 metres is worth 28.08 at Sunderland over 450.

**Trap 1 is the one to have in Australia.** It won 28.8% at Sandown Park over 515 metres, where an even draw gives 14.7%, and 27.7% at Richmond over 401. Among the 12 most uneven tracks and distances, trap 1 stood out clearly at 10. Healesville over 300 metres is the other way round: there trap 8 won most, 20.4% against 13.5%.

**In Great Britain few traps stand out.** Of 204 looked at, three were clear: trap 1 at Monmore over 480 metres won 21.6% where 18.3% was due, trap 6 at Harlow over 238 won 21.4% where 18.0% was due, and trap 5 at Doncaster over 450 only 14.3% where 19.9% was due.

**A much longer race costs a dog, and a new place costs it too.** Set beside the same dog's own later races, in rivals beaten of a hundred:

| The first race after a move | Great Britain | Australia |
|---|---|---|
| 100 metres or more longer | -1.6 (-2.5 to -0.7) | -5.1 (-6.0 to -4.2) |
| 25 to 99 metres longer | -0.9 (-2.6 to +0.9) | -1.9 (-2.5 to -1.2) |
| 25 to 99 metres shorter | +1.3 (-0.5 to +3.0) | +1.5 (+0.8 to +2.2) |
| 100 metres or more shorter | +0.5 (-0.4 to +1.4) | +2.5 (+1.7 to +3.4) |
| On top, never run at that distance | -3.2 (-4.2 to -2.2) | -2.8 (-3.4 to -2.3) |
| On top, at another track | -3.7 (-4.7 to -2.6) | -1.4 (-1.8 to -0.9) |

- In brackets stands where the true figure probably lies. Where that takes in 0, it can be luck.
- **The plain look says something else.** British dogs moved to a much shorter race beat 46.6% of their rivals before it and 48.5% after, which looks like a gain. Beside their own later races most of it is gone.
- **The figure for much longer races in Great Britain is a small one.** It was 2.0 in the first half of the races and 0.9 in the second, where it could be luck.

## Choices

| Choice | With | What it does |
|---|---|---|
| `--region AU` | every command | `GB`, `AU` or `IE`. `GB` when left out |
| `--file gb.jsonl` | every command | Where the races are kept. `greyhounds-GB.jsonl` in the folder you are in when left out. One file holds one country |
| `--json` | every command | Every figure as JSON |
| `--from`, `--to` | `read` | The first and last day. The last year up to yesterday when left out |
| `--top 50` | `ratings`, `traps` | How many to list |
| `--track Romford` | `ratings`, `distance` | Only dogs that last ran there, or only races there |
| `--reach 200` | `times` | List races up to so many metres longer or shorter. 60 when left out |
| `--test` | `ratings`, `times` | Judge it on later races that it has not seen |

## Use it in your own code

Everything works on a plain list of races, from a file or your own:

```python
from greyhound_analysis import Race, Runner
from greyhound_analysis import overview, ratings, traps

races = [
    # id, start, track, metres, then each dog with its trap, place and time
    Race(f"race {n}", f"2026-05-{n + 1:02}T19:00", "Northfield", 480, (Runner("Ann", 1, 1, 28.9), Runner("Bob", 2, 2, 29.1), Runner("Cat", 3, 3, 29.4), Runner("Dot", 4, None)))
    for n in range(10)
]
rated = ratings.walk(races, ratings.Settings())
print(rated.points("Ann") > rated.points("Dot"))       # True
print(overview.record(races, "Ann")["won"])            # 10
print(traps.table(races)[0]["won"], traps.table(races)[0]["due"])      # 100.0 25.0
```

| Module | What is in it |
|---|---|
| `store` | `read` from the API into a file, `load` it again |
| `overview` | `tracks` and `record` |
| `ratings` | `learn`, `walk`, `judge` and `Ratings`, with `chances` for a race that is still to come |
| `times` | `Scale`, with `worth` and `beside` |
| `traps` | `table` and `report` |
| `distance` | `report` and `verdict` |

[The tests](tests) try each of them on made-up greyhounds, where the truth is known. When all dogs are equal, the draw is even or a move does nothing, they find nothing.

## The API call it makes

[`GET /v1/results`](https://greyhoundapi.com/documentation/search-results), fifty races a call, a month at a time, and only in `read`. It says at the end how many calls it made. Over the minute's limit it waits as long as the API asks.

For anything else in the API, such as racecards, sectional times, trainers or breeding, use the [clients](https://github.com/GreyhoundAPI).

## Questions

**Which races are left out?** Those that were not run or are not held in full. Hurdle and handicap races count for `distance` and a dog's record, but not for ratings, times and traps, since those dogs jump or do not start level.

**Can I compare dogs of two tracks?** Yes, as far as dogs move between them. Where few do, take small gaps between the ratings lightly.

**Why is one track "too few to say"?** Traps take 300 races at a distance, times take 50, and a change of distance takes thirty moves of a kind by fifty dogs. Reading more days helps.

**Something is wrong or missing.** For the data or your account, use the [support page](https://greyhoundapi.com/support). For this tool, open an [issue](https://github.com/GreyhoundAPI/greyhound-analysis/issues).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The data is under the [API's terms](https://greyhoundapi.com/terms).
