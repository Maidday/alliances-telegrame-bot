

class Game:
    def __init__(self, chatID : int, step : int):
        self.chatID = chatID
        self.step = 240 if step is None else step