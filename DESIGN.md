## Design Summary

### 1. User story
As a Citi Bike newb that is scared of NYC drivers, I want a customizeable and transparent bike routing tool so that I can plan a safe route I feel comfortable with before I hit the road. 

### 2. Design
The user enters their ride preferences in the chat homepage for the following questions:
- Are you riding a CitiBike or your own bike (Y/N)
- Elevation: how hilly are you willing for your ride to be (1- flat, 5 - bring it on)
- Speed: how important is taking the fastest route to you right now (1 - I have all day, 5 - I'm running late this is life or death)
- Scenery: do you care whether your ride passes more trees, parks, and scenic side streets away from arterials, or not? (1 - could care less, 5 - I need to touch grass)

Default is 3, or neutral.

Alongside these values, the user can also enter wildcard text about anything else they want to note: "Add any other notes about your ride today..." This could include wanting to stop for coffee/food/restroom, an errand at a place midway, etc.


The responses to this survey are then mapped to a preference profile. The wildcard text is routed to the model and returns structured output via the class `ProfileTweaks` in `rider_profile.py`

The Planner reads 
- the start and end of the route and maps to coordinates. This mimics the architecture from my first project: Pelias is good at returning coordinates for landmarks and points of interest, where Geoclient is NYC's geocoder for street adresses and intersections. The best match of the two is kept in `places.py` and then Valhalla for routing and directions. Stops are passed to Valhalla as waypoints.
- Citi Bike GBPS for the nearest dock with bikes avalable within a 500m walking buffer
- USGS 10m DEM, bridge elevation artifacts smoothed with LiDAR data
- NYC DOT bike lane network with directions, OSM backup
- parks and trees data (see `scenery.py`) 

The planning agent proposes routes, while a critic agent scores each route against the user's preference profile to ensure that grade limits, detour ratio for waypoints, protected bike path percentage, etc. are all enforced. 'CriticVerdict` is passed back to the planner with a max of 3 rounds. 

The final routes are then displayed to the user for review, and they can select their favorite to export as a GPX for live navigation cues.


### 3. Evaluation

**Is it correct?**
For every combination of survey preferences, ensure that the max grade, share of protected bike lane segments, etc. are correct (i.e. if user selects no elevation/flat), does the tool provide a satisfactory route?
For example, test the percent overlap in route segments for a given selection of test routes (start and end location specified) with different user preference profiles about elevation.

**Is it different than existing routing tools?** Ideally this tool provides more uniwque routes for the user than Apple Maps or Google Maps based on their preferences. How do some of the routes selected compare to the ones I take all the time? What is the percent segment overlap?

**Is it able to encorperate ad-hoc additional requests?** For equivalent survey responses/start and end destinations but different entries in the text box (e.g. please add a public restroom stop or I want to stop to get lunch towards the end) how does performance hold?

**Ease of expanding to other areas:**
- How does OSM bike data compare to local NYC DOT data? What accuracy would be lost without storing local layers pre cached in GCP?
- How does 10m DEM elevation compare to LiDAR? Are certain hills missed?

**Qualitative Check:** Do the routes provided make sense based on my intuitive understanding of cycling in NYC? Do my friends agree?



### 4: Token cost
The cost is split roughly 70/30 planning/critic agent. When checked 12-9-26, `gemini-flash-3.5` costs $1.50/million input tokens + $9.00/million output tokens. The average run costs ~16k input tokens and ~4.5k output tokens (including reasoning, see `evals\results\report.md`), which equates to ~$0.05 per task. This could be reduced by getting rid of the planner/critic loop architecture, but this iteration is partly what provides a better route for the user. At this cost, it would likely be challenging to scale to a free app that gets heavy use. 

### 5: Metrics
If this tool was scaled up to many users, I would be curious about:
- GPX export rate: for every session started, how many people ended up downloading a route to upload in a third party navigation app?
- Number of messages per session: did users get a route they deemed satisfactory in one-shot, or did they go back and forth with the agent first?
- Latency: how long did it take for the agent to generate its first route?
- Frequency: for a given user, how often do they use the tool? Daily? Weekly? Monthly? Never?
- Cost: how much does this tool cost to host and run in GCP for each route generated? Would you need to collect subscription fees to maintain it?

### 6: Risks
Unlike the fine elevation filtering that was the motivation behind my rollerblading agent, there is a lot more existing competition for bike routing tools. I initially wanted to build up this tool for other cities. An agent can successfully retreive the correct city bike lane information and recreate this analysis in other areas, but not all datasets have a 1:1 analog. I also am less familiar currently with cycling in other cities than I am in NYC, so I am less able to intuitively judge the results. Because of these accuracy concerns, I decided to focus on NYC specifically.

Still though, there is a risk that this is tool falls inbetween uses-- it does not have the rich context that Google Maps does about their users, but instead relies on open source tools to geocode and provide stop recommendations along the route. The strength of this tool is in that it it combines multiple things in one place: strava suggests routes based on only cycling activity, which is skewed towards avid riders, not a cautious beginner. tools like komoot have a more built out UI with subscription features like the ability to inspect the route with street view, but have a limited route preference survey without the ability to add extra requests in plain language, and find custom errand waypoints for you. It also is unable to assess in live time where there are available citi bike docks at your location.