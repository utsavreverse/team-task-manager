"""
Imported all the models in the __init__.py file of the models package.
This will help the SQLModel to recognize the relationships between the models
and create the tables accordingly in the database.
"""

from .user import User
from .task import Task
from .token import Token
from .audit import Audit
from .task_assignment import TaskAssignment
