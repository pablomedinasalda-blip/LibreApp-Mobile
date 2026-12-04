"""Servicios de acceso a la API LibreApp v1."""

from services.api_client import ApiClient
from services.auth_service import AuthService
from services.authors_service import AuthorsService
from services.books_service import BooksService
from services.categories_service import CategoriesService
from services.dashboard_service import DashboardService
from services.departments_service import DepartmentsService
from services.loans_service import LoansService
from services.users_service import UsersService


class Services:
    """Agrupa un único ApiClient y los servicios que lo comparten."""

    def __init__(self, client: ApiClient | None = None):
        self.client = client or ApiClient()
        self.auth = AuthService(self.client)
        self.books = BooksService(self.client)
        self.authors = AuthorsService(self.client)
        self.users = UsersService(self.client)
        self.categories = CategoriesService(self.client)
        self.loans = LoansService(self.client)
        self.dashboard = DashboardService(self.client)
        self.departments = DepartmentsService(self.client)
