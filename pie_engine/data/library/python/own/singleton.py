class Config:
    _only = None

    def __new__(cls):
        if cls._only is None:
            cls._only = super().__new__(cls)
            cls._only.values = {}
        return cls._only


a, b = Config(), Config()
a.values["port"] = 8000
print(a is b, b.values)
