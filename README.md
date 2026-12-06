Tank Turn Tactics(or simply, Alliances) is a game designed by Luke Muscat.

This is my semester project for a college class - a realization of an Alliances game in a form of Telegram bot.

<h3>Rules.</h3>
Welcome to the Alliances! Your goal is to be the last Tank standing.
        <ul>
          <li>Each player starts with 3 HP and 1 AP in a random tile on a 20x20 grid.</li>
          <li>Players can perform actions at any moment they want as long as they have enough AP.</li>
          <li>Moving a tile, attacking and giving someone an AP point costs 1 AP.</li>
          <li>By spending 3 AP you can increase your influence range(3 at base), which determines how far can you reach.</li>
          <li>All players are awarded an additional AP point every 240 hours.</li>
          <li>Dead players join jurors and vote each round. All players with at least 3 votes recieve an additional AP.(Work in progress)</li>
          <li>May you be the last tank standing!</li>
        </ul>

<h3>Technology stack and third party libraries.</h3>
<ul>
  <li>Python 3.15</li>
  <li>asyncio and aiogram</li>
  <li>Pillow</li>
  <li>PyYAML</li>
  <li>sqlite3</li>
  <li>Singelton decorator</li>
</ul>
