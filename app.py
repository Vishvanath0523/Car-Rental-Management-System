from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
import urllib.parse
import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Use your exact connection string:
connection_string = (
    r"DRIVER={ODBC Driver 18 for SQL Server};"
    r"SERVER=Vishvanath-M\SQLEXPRESSS;"
    "DATABASE=CarRentalDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)
params = urllib.parse.quote_plus(connection_string)
app.config['SQLALCHEMY_DATABASE_URI'] = f"mssql+pyodbc:///?odbc_connect={params}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ------------------ DATABASE MODELS ------------------

class User(db.Model):
    __tablename__ = 'Users'
    __table_args__ = {'schema': 'dbo'}
    UserID = db.Column(db.Integer, primary_key=True)
    Username = db.Column(db.String(50), unique=True, nullable=False)
    Password = db.Column(db.String(255), nullable=False)
    FullName = db.Column(db.String(100))

class Customer(db.Model):
    __tablename__ = 'Customers'
    __table_args__ = {'schema': 'dbo'}
    CustomerID = db.Column(db.Integer, primary_key=True)
    FullName = db.Column(db.String(100), nullable=False)
    Phone = db.Column(db.String(20))
    Email = db.Column(db.String(100))
    LicenseNumber = db.Column(db.String(50), unique=True, nullable=False)

    rentals = db.relationship('Rental', back_populates='customer', foreign_keys='Rental.CustomerID')


    # Relationship 'rentals' is available via the Rental model.

class Car(db.Model):
    __tablename__ = 'Cars'
    __table_args__ = {'schema': 'dbo'}
    CarID = db.Column(db.Integer, primary_key=True)
    CarName = db.Column(db.String(100), nullable=False)
    CarImage = db.Column(db.String(255))
    Description = db.Column(db.String(1000))  # Using fixed length to avoid precision issues

class Rental(db.Model):
    __tablename__ = 'Rentals'
    __table_args__ = {'schema': 'dbo'}
    RentalID = db.Column(db.Integer, primary_key=True)
    CarID = db.Column(db.Integer, db.ForeignKey('dbo.Cars.CarID'), nullable=False)
    CustomerID = db.Column(db.Integer, db.ForeignKey('dbo.Customers.CustomerID'), nullable=False)
    LicenseNumber = db.Column(db.String(50), db.ForeignKey('dbo.Customers.LicenseNumber'), nullable=False)
    RentalDate = db.Column(db.Date, nullable=False)
    ReturnDate = db.Column(db.Date)

    car = db.relationship('Car', backref=db.backref('rentals', lazy=True))
    customer = db.relationship('Customer', back_populates='rentals', foreign_keys=[CustomerID])



class Payment(db.Model):
    __tablename__ = 'Payments'
    __table_args__ = {'schema': 'dbo'}
    PaymentID = db.Column(db.Integer, primary_key=True)
    RentalID = db.Column(db.Integer, db.ForeignKey('dbo.Rentals.RentalID'), nullable=False)
    Amount = db.Column(db.Numeric(10, 2))
    PaymentDate = db.Column(db.Date)

    rental = db.relationship('Rental', backref=db.backref('payments', lazy=True))

class Maintenance(db.Model):
    __tablename__ = 'Maintenance'
    __table_args__ = {'schema': 'dbo'}
    MaintenanceID = db.Column(db.Integer, primary_key=True)
    CarID = db.Column(db.Integer, db.ForeignKey('dbo.Cars.CarID'), nullable=False)
    ServiceDate = db.Column(db.Date, nullable=False)
    Details = db.Column(db.Text)
    Cost = db.Column(db.Numeric(10, 2))

    car = db.relationship('Car', backref=db.backref('maintenance', lazy=True))

# ------------------ ROUTES ------------------

@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('cars'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(Username=username).first()
        if user and user.Password == password:
            session['username'] = username
            return redirect(url_for('cars'))
        else:
            flash('Invalid username or password', 'danger')
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        fullname = request.form['fullname']
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(Username=username).first():
            flash('Username already exists!', 'danger')
            return redirect(url_for('signup'))
        new_user = User(Username=username, Password=password, FullName=fullname)
        db.session.add(new_user)
        db.session.commit()
        flash('Account created! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/cars')
def cars():
    if 'username' not in session:
        return redirect(url_for('login'))
    cars_list = Car.query.all()
    return render_template('cars.html', cars=cars_list)

@app.route('/customers')
def customers():
    if 'username' not in session:
        return redirect(url_for('login'))
    customer_list = Customer.query.all()
    return render_template('customers.html', customers=customer_list)

@app.route('/add_rental', methods=['GET', 'POST'])
def add_rental():
    if 'username' not in session:
        return redirect(url_for('login'))
    cars_list = Car.query.all()
    if request.method == 'POST':
        car_id = request.form['car_id']
        # Get customer name from textbox
        customer_name = request.form['customer_name'].strip()
        rental_date = datetime.datetime.strptime(request.form['rental_date'], '%Y-%m-%d')
        return_date_str = request.form.get('return_date')
        return_date = datetime.datetime.strptime(return_date_str, '%Y-%m-%d') if return_date_str else None

        # Try to find an existing customer with that name (case-insensitive)
        customer = Customer.query.filter(Customer.FullName.ilike(customer_name)).first()
        if not customer:
            # Create a new customer record with the provided name
            customer = Customer(FullName=customer_name)
            db.session.add(customer)
            db.session.commit()  # Commit to generate CustomerID

        rental = Rental(CarID=car_id, CustomerID=customer.CustomerID, RentalDate=rental_date, ReturnDate=return_date)
        db.session.add(rental)
        db.session.commit()
        flash('Rental added successfully!', 'success')
        return redirect(url_for('cars'))
    return render_template('add_rental.html', cars=cars_list)


@app.route('/add_car', methods=['GET', 'POST'])
def add_car():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        car_name = request.form['car_name']
        car_image = request.form['car_image']
        description = request.form['description']
        new_car = Car(CarName=car_name, CarImage=car_image, Description=description)
        db.session.add(new_car)
        db.session.commit()
        flash('Car added successfully!', 'success')
        return redirect(url_for('cars'))
    return render_template('add_car.html')

@app.route('/edit_car/<int:car_id>', methods=['GET', 'POST'])
def edit_car(car_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    car = Car.query.get_or_404(car_id)
    if request.method == 'POST':
        car.CarName = request.form['car_name']
        car.CarImage = request.form['car_image']
        car.Description = request.form['description']
        db.session.commit()
        flash('Car updated successfully!', 'success')
        return redirect(url_for('cars'))
    return render_template('edit_car.html', car=car)

@app.route('/delete_car/<int:car_id>', methods=['POST'])
def delete_car(car_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    car = Car.query.get_or_404(car_id)
    db.session.delete(car)
    db.session.commit()
    flash('Car deleted successfully!', 'success')
    return redirect(url_for('cars'))

@app.route('/car_details/<int:car_id>')
def car_details(car_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    car = Car.query.get_or_404(car_id)
    rentals = Rental.query.filter_by(CarID=car_id).all()
    payments = []
    for rental in rentals:
        for payment in rental.payments:
            payments.append(payment)
    maintenance_records = Maintenance.query.filter_by(CarID=car_id).all()
    return render_template('car_details.html', car=car, rentals=rentals, payments=payments, maintenance_records=maintenance_records)

@app.route('/add_customer', methods=['GET', 'POST'])
def add_customer():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        fullname = request.form['fullname']
        phone = request.form.get('phone')
        email = request.form.get('email')
        licensenumber = request.form.get('licensenumber')
        new_customer = Customer(FullName=fullname, Phone=phone, Email=email,LicenseNumber=licensenumber)
        db.session.add(new_customer)
        db.session.commit()
        flash('Customer added successfully!', 'success')
        return redirect(url_for('customers'))
    return render_template('add_customer.html')

@app.route('/edit_customer/<int:customer_id>', methods=['GET', 'POST'])
def edit_customer(customer_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    customer = Customer.query.get_or_404(customer_id)

    if request.method == 'POST':
        new_license_number = request.form['licensenumber'].strip()
        old_license_number = customer.LicenseNumber

        # Check if the new license number is different
        if new_license_number != old_license_number:
            # Check if the new license number already exists
            existing_customer = Customer.query.filter_by(LicenseNumber=new_license_number).first()
            if existing_customer:
                flash('License number already exists. Please choose a different one.', 'danger')
                return redirect(url_for('edit_customer', customer_id=customer_id))

        try:
            # Update customer details
            customer.FullName = request.form['fullname']
            customer.Phone = request.form['phone']
            customer.Email = request.form['email']
            customer.LicenseNumber = new_license_number
            db.session.commit()

            flash('Customer updated successfully!', 'success')
        except Exception as e:
            db.session.rollback()
            flash('An error occurred while updating the customer.', 'danger')
            print(f"Error: {e}")

        return redirect(url_for('customers'))

    return render_template('edit_customer.html', customer=customer)





@app.route('/delete_customer/<int:customer_id>', methods=['POST'])
def delete_customer(customer_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    customer = Customer.query.get_or_404(customer_id)
    # Delete associated rentals and for each rental, delete associated payments
    for rental in customer.rentals:
        for payment in rental.payments:
            db.session.delete(payment)
        db.session.delete(rental)
    db.session.delete(customer)
    db.session.commit()
    flash('Customer and associated rentals/payments deleted successfully!', 'success')
    return redirect(url_for('customers'))

@app.route('/add_maintenance', methods=['GET', 'POST'])
def add_maintenance():
    if 'username' not in session:
        return redirect(url_for('login'))
    cars_list = Car.query.all()
    if request.method == 'POST':
        car_id = request.form['car_id']
        service_date = datetime.datetime.strptime(request.form['service_date'], '%Y-%m-%d')
        details = request.form['details']
        try:
            cost = Decimal(request.form['cost']).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            flash('Invalid cost value', 'danger')
            return redirect(url_for('add_maintenance'))
        # Convert cost to float to avoid precision binding issues.
        maintenance = Maintenance(CarID=car_id, ServiceDate=service_date, Details=details, Cost=float(cost))
        db.session.add(maintenance)
        db.session.commit()
        flash('Maintenance record added successfully!', 'success')
        return redirect(url_for('cars'))
    return render_template('add_maintenance.html', cars=cars_list)

@app.route('/add_payment', methods=['GET', 'POST'])
def add_payment():
    if 'username' not in session:
        return redirect(url_for('login'))
    rentals = Rental.query.all()
    if request.method == 'POST':
        rental_id = request.form['rental_id']
        try:
            amount = Decimal(request.form['amount']).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) # 1.235 -> 1.24, 1.234 -> 1.23
        except InvalidOperation:
            flash('Invalid amount value', 'danger')
            return redirect(url_for('add_payment'))
        payment_date = datetime.datetime.strptime(request.form['payment_date'], '%Y-%m-%d')
        payment = Payment(RentalID=rental_id, Amount=float(amount), PaymentDate=payment_date)
        db.session.add(payment)
        db.session.commit()
        flash('Payment added successfully!', 'success')
        return redirect(url_for('cars'))
    return render_template('add_payment.html', rentals=rentals)

@app.route('/print_customer/<int:customer_id>')
def print_customer(customer_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    customer = Customer.query.get_or_404(customer_id)
    return render_template('print_customer.html', customer=customer)

if __name__ == '__main__': 
    app.run(debug=True)
