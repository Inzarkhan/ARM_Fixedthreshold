import time

def fibonacci(n):
    if n <= 0:
        return 0
    elif n == 1:
        return 1
    else:
        return fibonacci(n - 1) + fibonacci(n - 2)

def main():
    start_time = time.time()
    n = 40  # Adjust this value to increase or decrease the workload
    result = fibonacci(n)
    end_time = time.time()
    execution_time = end_time - start_time

    print(f"The {n}th Fibonacci number is: {result}")
    print(f"Execution time: {execution_time:.2f} seconds")

if __name__ == "__main__":
    main()
