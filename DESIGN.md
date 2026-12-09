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
- the start and end of the route and maps to coordinates. This mimics the architecture from my first project: Geoclient (NYC's geocoder for street adresses and intersections) is tried first, and falls back to Pelias (Stadia Maps' geocoder). The locations are then passed to Valhalla for routing and directions.
- Citi Bike GBPS for the closest dock to destination with spaces avalable
- USGS 10m DEM, bridge elevation artifacts smoothed with LiDAR data
- NYC DOT bike lane network with directions
- parks and trees data (see `scenery.py`) 

The planning agent proposes routes, while a critic agent scores each route against the user's preference profile to ensure that the returned route has the proper bike lane share, open dock, scenery, etc. 'CriticVerdict` is passed back to the planner with a max of 3 rounds. 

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
The cost is split roughly 70/30 planning/critic agent. When checked 12-9-26, `gemini-3.5-flash` costs $1.50/million input tokens + $9.00/million output tokens. The average run costs ~16k input tokens and ~2.5k output tokens (including reasoning, see `evals\results\report.md`), which equates to ~$0.05 per task. This could be reduced by getting rid of the planner/critic loop architecture, but this iteration is partly what provides a better route for the user. At this cost, it would likely be challenging to scale to a free app that gets heavy use. 

### 5: Metrics
If this tool was scaled up to many users, I would be curious about:
- GPX export rate: for every session started, how many people ended up downloading a route to upload in a third party navigation app?
- Number of messages per session: did users get a route they deemed satisfactory in one-shot, or did they go back and forth with the agent first?
- Latency: how long did it take for the agent to generate its first route?
- Frequency: for a given user, how often do they use the tool? Daily? Weekly? Monthly? Never?
- Cost: how much does this tool cost to host and run in GCP for each route generated? Would you need to collect subscription fees to maintain it?

### 6: Risks
- Relying on OSM
    - routing with Valhalla depends on public OSM data. In NYC, this is very well maintained and aligns with DOT's bike lane data, but to expand this tool to other cities this would be a limitation. 
    - stops depend on OSM place names, not a Google search with precise hours and ratings.
- Data changes- construction, street closures, docks that fill up during your ride, etc. are not represented by this tool.
- The agent design is not deterministic, and may return different stops or routes for the same request.
- grade data has varying precision- this time I used LiDAR to correct for artifacts around bridges that are >300m, but the rest uses the 10m DEM that extends to all 5 boroughs
