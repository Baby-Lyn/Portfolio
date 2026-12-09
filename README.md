# Baby Lyn Portfolio

**Live website:** [View my portfolio](https://baby-lyn.github.io/Portfolio/)

## About

I am a BSIT 3rd Year student interested in designing websites, with a focus on frontend development and UI/UX design.
My portfolio presents my work in web development and UI/UX design, along with my project contributions.

## Technologies Used

- Python and Flask — the language and framework I used to build the website: pages, the admin panel and form handling
- Local SQLite database — stores my projects, skills, education, certificates and messages on my own computer
- GitHub Pages — website hosting

## Featured Projects

| Project | Purpose | Tools | My contribution | Evidence |
|---|---|---|---|---|
| PH Sari-Sari Manager | Inventory and sales management for sari-sari store owners | JavaScript, HTML, CSS | Built the full system on my own: stock monitoring, sales records, customer debt (utang) tracking and low-stock alerts | [View](https://baby-lyn.github.io/Sari-sari-Store-Manager/) |
| Kitsune (Study Den) | Student productivity: assignments, subjects, notes and study progress | JavaScript, HTML, CSS | Built the full app on my own: deadline tracking, subject organization, notes and a focus timer | [View](https://baby-lyn.github.io/PawTrack/) |
| LaundryEase | Laundry shop management and order tracking | JavaScript, HTML, CSS | Built the full system on my own: customer records, orders, service charges, payments and an order status dashboard | Add link |

## Screenshot

![Preview of my portfolio homepage](assets/portfolio-preview.png)

## Run Locally

1. Clone or download this repository: `git clone https://github.com/Baby-Lyn/portfolio.git`
2. Install Python 3, then install Flask: `pip install flask`
3. Set an admin password, then start the site:
   - macOS / Linux: `ADMIN_PASSWORD=your-password python app.py`
   - Windows: `set ADMIN_PASSWORD=your-password` then `python app.py`

   Run these from inside the `portfolio` folder. The database is created automatically on first run.
4. Open http://127.0.0.1:5000 in your browser. To edit content, sign in at `/admin` with the password you set.

## Folder Structure

- `portfolio/app.py` — Flask app: pages, admin panel and database setup
- `portfolio/templates/` — HTML pages (home, about, experiences, skills, projects, contact and admin)
- `portfolio/static/` — stylesheets (`style.css`, `admin.css`) and uploaded images and certificates (`uploads/`)
- `portfolio/instance/` — SQLite database, created automatically on first run

## Credits

- Google Fonts — typefaces used across the site
- Profile photo — my own

## Contact

- [GitHub profile](https://github.com/Baby-Lyn)
- [LinkedIn profile](https://www.linkedin.com/in/baby-lyn-marin-306668417/)
- Email: marinbabylyn@gmail.com
