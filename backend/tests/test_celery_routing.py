from app.workers.tasks import celery_app

def test_celery_queue_routing():
    # Assert Celery config includes routing map
    routes = celery_app.conf.task_routes
    assert routes is not None
    
    assert routes["app.workers.tasks.execute_planner_task"]["queue"] == "planner"
    assert routes["app.workers.tasks.execute_research_task"]["queue"] == "research"
    assert routes["app.workers.tasks.execute_execution_task"]["queue"] == "execution"
    assert routes["app.workers.tasks.execute_verification_task"]["queue"] == "verification"
