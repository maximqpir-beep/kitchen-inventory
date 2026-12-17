"""Общий контекст и настройки списка для классовых представлений."""


class DataMixin:
    page_title = ""
    active = ""
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(page_title=self.page_title, active=self.active)
        page = context.get("page_obj")
        if page is not None:
            params = self.request.GET.copy()

            def encoded_link(number):
                query = params.copy()
                query["page"] = number
                return query.urlencode()

            context.update(
                page=page.number,
                previous=(
                    encoded_link(page.previous_page_number())
                    if page.has_previous() else None
                ),
                following=(
                    encoded_link(page.next_page_number())
                    if page.has_next() else None
                ),
            )
        return context
