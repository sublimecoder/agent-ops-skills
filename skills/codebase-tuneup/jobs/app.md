# app: where time and money go

Measure on the live app or a production-like copy, read-only. Without access to bills or production, say so and rank by user wait only.

| Look at | Measure |
|---|---|
| First load | bytes on the wire per page and file type; compression really used; unused code or translations sent |
| Requests | the same request twice on one page; requests one after another that could run together; lists without a limit |
| Database | total time per query shape (calls times mean), not the slowest single query; queries inside loops; columns read and never used |
| Background work | jobs that run with nothing to do; polling where an event exists |
| Bill | the three largest lines, and what drives each |

- Load tests run on an isolated copy with a memory limit, never beside other heavy work. Build the big data set in steps and watch free memory.
- Try the bad cases: a very large account, a slow network, a dropped connection, leaving a page and coming back, two writes at once.
- A change to a query that also decides who may see a row needs a separate access review.
- One short sample is not a baseline. Use the database's own totals over days, and note the hour and weekday.
- Multiply every saving by how often it happens. A 30 ms saving on 50 calls a day is not a win.
- Find what sets the bill before tuning. If the machine size is fixed, faster queries save nothing.
- Prove a response did not change: compare status, headers and body before and after.
- After the deploy, rerun the measurement on the live app, and check that the new build is the one answering.

Done when the top five costs each have a measured fix, a ruled-out reason, or an owner.
