## How to run locally
1. Type `python -m venv .venv` into the project folder and activate it with `.venv\Scripts\Activate.ps1`, then `python -m pip install -r requirements.txt`.
2. Create a `.streamlit/secrets.toml` file in the project folder with your Gemini key:
   ```
   GEMINI_API_KEY = "your-key-here"
   GEMINI_MODEL = "gemini-3.6-flash"
   ```
2. `python -m streamlit run app.py`


## Make real replays (I have already done this step and saved the reulsts inside of the "replays" folder. It is also available through the website so you don't need to do this locally.)
IMPORTANT: THIS TRACE WAS DONE TO SHOW A SUGGESTION THE AI MADE THAT USED TO FIX AN ERROR. IF YOU RERUN IT THEN IT WOULD CREATE A JSON FILE BASED ON THE FIXED VERSION OF THE CODE AND NOT THE ORIGINAL CODE THAT I DID THE RUN FOR. THE ORIGINAL RUN IS SAVED IN THE 'REPLAYS' FOLDER AND THAT IS THE RESPONSE THAT I USED TO UPDATE MY 'calculator.py" CODE
1. Go inside the project folder that contains make_replay.py
2. You may need to type "pip uninstall importnb" first because it causes an error if you don't
3. run "python make_replay.py calculator --live" and the json run will be saved inside "replays/calculator.json"
4. Replace "calculator" with "task_counter" to get the other example

