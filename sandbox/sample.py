def hello(name: str = "world") -> str:
    return f"Hello, {name}!"


class Greeter:
    def __init__(self, greeting: str = "Hi") -> None:
        self.greeting = greeting

    def greet(self, name: str) -> str:
        return f"{self.greeting}, {name}!"

    def __repr__(self) -> str:
        return f"Greeter(greeting={self.greeting!r})"
