# Introduction to Apache Airflow & DAGs

Welcome to the beginner's guide to creating an Apache Airflow DAG! 

**Apache Airflow** is an open-source platform used to programmatically author, schedule, and monitor workflows. Workflows in Airflow are constructed as **DAGs** (Directed Acyclic Graphs).

A **DAG** is a collection of all the tasks you want to run, organized in a way that reflects their relationships and dependencies. 
- **Directed** means the workflow flows in one specific direction (e.g., Task A must run before Task B).
- **Acyclic** means the workflow doesn't contain any loops that run infinitely; it progresses forward to an endpoint. 

## Tutorial: How to Create Your First Airflow DAG

In this tutorial, we will create a simple DAG that executes a couple of bash commands and runs a Python function, specifying the order in which they should run.

### Prerequisites for Local Development (Windows)

Apache Airflow is primarily designed for Linux/Unix environments. To develop, run, and test DAGs locally on a Windows desktop, the most straightforward and officially supported method is using Windows Subsystem for Linux (WSL).

**Step-by-Step WSL Setup:**
1. **Install WSL:** Open PowerShell as Administrator and run:
   ```powershell
   wsl --install
   ```
   *Restart your computer if prompted.*
2. **Setup Linux:** Open your new Linux distribution (e.g., Ubuntu) from the Start Menu and create a Unix username and password.
3. **Install Python & pip:** Inside your WSL Ubuntu terminal, run:
   ```bash
   sudo apt update
   sudo apt install python3 python3-pip python3-venv -y
   ```
4. **Create a Virtual Environment:** It's best practice to keep Airflow isolated.
   ```bash
   python3 -m venv airflow_env
   source airflow_env/bin/activate
   ```
5. **Install Apache Airflow:** Finally, install Airflow within your active virtual environment:
   ```bash
   pip install apache-airflow
   ```

*(Note: If you strictly want to write Python DAG code in your IDE without running/testing it locally, you only need standard Windows Python installed. However, executing the DAGs to test them requires WSL or Docker).*

### Step 1: Import the Required Modules

First, we need to import the DAG class, as well as the Operators we intend to use. Operators are the building blocks of Airflow, representing a single task in a DAG.

```python
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
```

### Step 2: Define Default Arguments

Default arguments are a dictionary of parameters that apply to all tasks in the DAG, making it easier to maintain common settings.

```python
default_args = {
    'owner': 'airflow',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}
```

### Step 3: Instantiate the DAG

Now, we create the DAG object. We need to give it a unique `dag_id`, pass in our `default_args`, and specify a `schedule_interval` and `start_date`.

```python
# Create a DAG instance
with DAG(
    dag_id='my_first_dag',
    default_args=default_args,
    description='A simple tutorial DAG',
    schedule_interval=timedelta(days=1), # Run once a day
    start_date=datetime(2023, 1, 1),
    catchup=False,
    tags=['example'],
) as dag:
```

### Step 4: Define the Tasks

Tasks are instantiated Operators. Let's create two tasks using the `BashOperator` and one using the `PythonOperator`.

```python
    # A simple bash task
    task_1 = BashOperator(
        task_id='print_date',
        bash_command='date',
    )

    # A simple python task
    def print_hello():
        print("Hello from Python!")

    task_2 = PythonOperator(
        task_id='print_hello',
        python_callable=print_hello,
    )

    # Another bash task
    task_3 = BashOperator(
        task_id='sleep',
        depends_on_past=False,
        bash_command='sleep 5',
        retries=3,
    )
```

### Step 5: Set Task Dependencies

This is where the "Directed" part of DAG comes into play. We need to tell Airflow the order to execute these tasks in.
In Airflow, we can use the bitshift operators `>>` and `<<` to set dependencies.

```python
    # Set the dependencies
    # task_1 runs first, then task_2 and task_3 can run concurrently
    task_1 >> [task_2, task_3]
```

### Full Code Example (`my_first_dag.py`)

Place this entire script in your Airflow `dags` folder (typically `~/airflow/dags/`).

```python
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

def print_hello():
    return 'Hello world from first Airflow DAG!'

default_args = {
    'owner': 'user',
    'retries': 5,
    'retry_delay': timedelta(minutes=2)
}

with DAG(
    dag_id='our_first_dag_v5',
    default_args=default_args,
    description='This is our first dag that we write',
    start_date=datetime(2023, 10, 1),
    schedule_interval='@daily'
) as dag:
    
    task1 = BashOperator(
        task_id='first_task',
        bash_command="echo hello world, this is the first task!"
    )

    task2 = BashOperator(
        task_id='second_task',
        bash_command="echo hey, I am task2 and will be running after task1!"
    )

    task3 = BashOperator(
        task_id='third_task',
        bash_command="echo hey, I am task3 and will be running after task1 at the same time as task2!"
    )

    task1 >> [task2, task3]
```

### Step 6: Test Your DAG

1.  **Check for Parse Errors:** Run `python my_first_dag.py` in your terminal. If it returns without errors, your DAG is syntactically sound.
2.  **View in UI:** Start the Airflow webserver and scheduler (`airflow webserver -D` and `airflow scheduler -D`). Navigate to `http://localhost:8080`, and you should see `our_first_dag_v5` listed.
3.  **Run it!** Toggle the DAG to "On" in the UI and trigger it manually to watch your tasks execute!
# VRSDag
