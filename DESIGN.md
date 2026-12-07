# Design Summary

## 1. User story
"As a safety-conscious NYC cyclist, I want to plan a customized route to my destination so that I feel comfortable on the streets based on my preferences for incline, speed, and scenery."

## 2. Design
The user enters their ride preferences in the chat homepage for the following questions:
Are you riding a CitiBike or your own bike (Y/N)
Elevation: how hilly are you willing for your ride to be (1- flat, 5 - bring it on)
Speed: how important is taking the fastest route to you right now (1 - I have all day, 5 - I'm running late this is life or death)
Scenery: do you care whether your ride passes more trees, parks, and scenic side streets away from arterials, or not? (1 - could care less, 5 - I need to touch grass)
Default is 3, or neutral.

Alongside these values, the user can also enter wildcard text about anything else they want to note: "Add any other notes about your ride today..." This could include wanting to stop for coffee/food/restroom, an errand at a place midway, etc.


The responses to this survey are then mapped to a preference profile. 

The planning agent proposes routes, while a critic agent scores each route against the user's preference profile and higher res local data on the elevation and bike lanes before sending comments back to the planner. If the user specified that they are riding a CitiBike, live dock locations and bike availability is factored into the route. 

The final routes are then displayed to the user for review, and they can select their favorite to export as a GPX.


## 3. Evaluation
Offline Eval Suite:

Is it correct?
For every combination of survey preferences, ensure that the max grade, share of protected bike lane segments, etc. are correct (i.e. if user selects no elevation/flat), does the tool provide a satisfactory route?
For example, test the percent overlap in route segments for a given selection of test routes (start and end location specified) with different user preference profiles about elevation.

Is it different than existing routing tools?
- Ideally this tool provides better routes for the user than Apple Maps or Google Maps. How do some of the routes selected compare to the ones I take all the time? What is the percent segment overlap?

Is it able to encorperate ad-hoc additional requests?
- For equivalent survey responses/start and end destinations but different entries in the text box (e.g. please add a public restroom stop or I want to stop to get lunch towards the end) how does performance hold?

Ease of expanding to other areas:
- How does OSM bike data compare to local NYC DOT data? What accuracy would be lost without storing local layers pre cached in GCP?

Qualitative Check: 
- Do the routes provided make sense based on my intuitive understanding of cycling in NYC? Do my friends agree?



## 4: Token cost
Estimate of how much the agent costs to run per-task: TODO

## 5: Metrics
If this tool was scaled up to many users, I would be curious about:
- GPX export rate: for every session started, how many people ended up downloading a route to upload in a third party navigation app?
- Number of messages per session: did users get a route they deemed satisfactory in one-shot, or did they go back and forth with the agent first?
- Latency: how long did it take for the agent to generate its first route?
- Frequency: for a given user, how often do they use the tool? Daily? Weekly? Monthly? Never?
- Cost: how much does this tool cost to host and run in GCP for each route generated? Would you need to collect subscription fees to maintain it?

## 6: Risks
TODO