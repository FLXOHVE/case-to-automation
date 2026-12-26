"""A fictional, in-memory task list used only by the offline demonstration."""


class TaskList:
    def __init__(self):
        self.tasks = {key: {"completed": key == "C", "archived": False} for key in "ABC"}

    def visible_ids(self, mode="All"):
        wanted = {"All": None, "Active": False, "Completed": True}[mode]
        return [key for key, task in self.tasks.items() if not task["archived"]
                and (wanted is None or task["completed"] == wanted)]

    def complete(self, task_id):
        self.tasks[task_id]["completed"] = True

    def archive(self, task_id):
        task = self.tasks[task_id]
        if not task["completed"]:
            raise ValueError("Only completed tasks can be archived")
        task["archived"] = True

    def archived_ids(self):
        return [key for key, task in self.tasks.items() if task["archived"]]
