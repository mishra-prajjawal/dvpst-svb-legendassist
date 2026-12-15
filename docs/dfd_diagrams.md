# FoodConnect data flows

Level 0
Donor → FoodConnect → recipient
Administrator → FoodConnect → registration review

Level 1
Login → session → authorized dashboard
Post → validate → save → broadcast refresh
Search → local filtering → claim → collection → quality feedback

Level 2
Verified NGO → claim request → conditional update
The update requires no existing claimant and a future expiry.
One changed row → success and contact details.
Zero changed rows → conflict and refreshed availability.
