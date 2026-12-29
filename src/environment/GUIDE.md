# Person 1 Guide: Virtual Home & Environment

## Chalane ka tareeqa
1. Python install karein (python.org), "Add to PATH" tick karein.
2. Is folder mein terminal kholein.
3. `pip install -r requirements.txt`
4. `python main.py`
5. Tests: `python -m unittest -v`

## Files
- environment.py: rooms, walls, doors, furniture, dock, obstacles, grid
- main.py: Pygame window
- test_environment.py: aapke 5 test cases

## Code kaise samjhein
- Ghar 24 x 16 cells ka grid hai. 0 = khali, 1 = deewar, 2 = furniture, 3 = obstacle.
- reset(): pehle sab deewar, phir rooms aur doors khali, phir furniture rakha jata hai.
- is_free(): robot sirf khali cell par ja sakta hai.
- neighbors(): robot 4 directions mein chalta hai.
- Har room ke 2 doors hain, is liye ek raasta band ho to doosra mil sakta hai.

## Team ko kya dena hai
    from environment import HomeEnvironment, DOCK, TARGETS
    env = HomeEnvironment()
- Person 2 (Navigation): env.neighbors(cell), env.is_free(cell)
- Person 3 (Battery): DOCK
- Person 4 (Emergency): env.room_of(cell)
- Person 5 (Dashboard): env.to_json()
Positions hamesha (x, y) hain. Ye format team se shuru mein confirm kar lein.

## Pitch Opening (aapka hissa)
"Assalam-o-Alaikum. Akele rehne wale buzurg aksar dawa bhool jate hain, aur emergency mein
madad der se pohanchti hai. Humara project Virtual Elderly-Care Robot Simulation hai, jo
ghar mein navigate karta hai, reminders deta hai, battery khud charge karta hai aur caregiver
ko alert bhejta hai. Main ne multi-room virtual home aur obstacle layout banaya hai, taake
robot real ghar jaisi constraints mein test ho sake."

## Demo (1 minute)
1. Window chalayein, 4 rooms aur dock dikhayein.
2. G dabayein: "Ye occupancy grid hai."
3. Door par click kar ke obstacle lagayein, phir D se random obstacle.
4. R se reset karein.

## Viva sawal
- Grid map kyun? Simple hai aur A* is par seedha chalta hai.
- Occupancy grid kya hai? Har cell batata hai ke jagah khali hai ya bhari.
- Dynamic obstacle kya hai? Jo simulation chalte waqt add ya remove ho.
- Test kaise kiya? Sab rooms dock se reachable, deewar blocked, door band ho to doosra raasta.
- Limitation? Robot ek cell ka mana gaya hai aur real sensors nahi hain.
