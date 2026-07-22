def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    # BUG: There is no error handling for division by zero here!
    if b==0:
        return "Error: Cannot divide by zero"
    return a / b

if __name__ == "__main__":
    print("Welcome to the Simple Calculator")
    print("10 + 5 =", add(10, 5))
    print("10 / 2 =", divide(10, 2))
    # This next line will crash the program with a ZeroDivisionError
    print("10 / 0 =", divide(10, 0))