from catalog.models import Product, ProductImage, ProductPrice, Category, Seria
from .Tools import HEADERS, change_category, change_category_modul, file_path, product_images_path, num_check
from update.models import File
from bs4 import BeautifulSoup
import requests
import time
import openpyxl
import re
import logging

logger = logging.getLogger(__name__)

def get_peredpokoi_products_gerbor():
    logger.info('get_peredpokoi_products_gerbor: початок імпорту')
    row = 0
    
    path = File.objects.get(id=22).files
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[0]
    stock=[]
    external_category = 'get_peredpokoi_products_gerbor'

    for r in range(sheet.max_row):
            r += 1
            cell = str(sheet[r][2].value)

            if cell == 'ПЕРЕДПОКОЇ':
                row = r


    for r in range(sheet.max_row):
        r += row
        cell = str(sheet[r][2].value)

        if cell =='КУХНІ':
            break

        elif str(sheet[r+1][1].value) == '1':
            name = str(sheet[r][2].value)
            prom = name.lower()
            modul_prom = prom.replace(' ', '')

            #Оновлюємо дані
            category = Category.objects.get(id=6)
            manufacturer_id = 8


            #Оновлюємо дані про серію
            serias = Seria.objects.filter(external_id=modul_prom,\
                                            manufacturer_id=manufacturer_id)
            
            if serias.exists():
                #Оновлюємо
                seria = serias.first()

                logger.info('Серія вже існує: %s (id=%s)', seria.name, seria.id)

                
            else:
                #Додаємо
                seria = Seria.objects.create(
                    manufacturer_id=manufacturer_id,
                    name=name,
                    external_id=modul_prom
                )
                seria.save()

                logger.info('Додано серію: %s (id=%s)', name, seria.id)

                
            #---------------------------------------------------

            while True:
                r += 1
                try:
                    name = sheet[r][2].value
                    price = int(sheet[r][7].value)
                    prom = str(sheet[r][3].value)
                    

                    #Оновлюємо дані про товар
                    products = Product.objects.filter(external_id=prom,\
                                                      manufacturer_id=manufacturer_id,\
                                                        external_category='get_peredpokoi_products_gerbor',\
                                                            external_seria=modul_prom)

                    if products.exists():
                        #Оновлюємо
                        product = products.first()
                        product.external_category = 'get_peredpokoi_products_gerbor'
                        product.save()

                        product_price = product.prices.filter(is_main=True).first()
                        product_price.price = price
                        product_price.save()

                        logger.info('Оновлено товар: %s (id=%s)', product.name, product.id)
                        stock.append(product.id)

                        
                    
                    else:
                        #Додаємо
                        product = Product.objects.create(
                            seria=seria,
                            manufacturer_id=manufacturer_id,
                            name=name,
                            external_id=prom,
                            external_category='get_peredpokoi_products_gerbor',
                            external_seria=modul_prom
                        )
                        product.category.add(category)

                        product.save()

                        product_price = ProductPrice.objects.create(
                            product=product,
                            is_main=True,
                            price=price
                        )

                        logger.info('Додано товар: %s (id=%s)', name, product.id)

                        stock.append(product.id)

                        
                    #---------------------------------------------------
                    
                except:
                    logger.debug('Список товарів закінчився на рядку %s', row, exc_info=True)
                    break

    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)
    logger.info('Видаляємо товари, яких немає в наявності')
    logger.info('Актуальних товарів: %s', len(stock))
    for product in products:

        if product.id not in stock:
            product.delete()
            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)
    
    logger.info('Видаляємо порожні серії')
    Seria.objects.filter(products__isnull=True).delete()

    logger.info('get_peredpokoi_products_gerbor: імпорт завершено, актуальних товарів: %s', len(stock))
    


def get_peredpokoi_products_svitmebliv():
    logger.info('get_peredpokoi_products_svitmebliv: початок імпорту')
    modul_cards = []
    product_cards = []
    modul_id = 0
    prod_id = 0

    path = File.objects.get(id=13).files
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[0]

    logger.info('Читаємо немодульні передпокої')
    for r in range(sheet.max_row):
        r += 1
        for c in range(sheet.max_column):
            cell = str(sheet[r][c].value)
            match = re.search("Прихожі", cell)

            if match:
                logger.info('Знайдено розділ: %s (рядок %s)', cell, r)
                while True:
                    r += 1
                    try:
                        name = sheet[r][c].value
                        
                        price = int(sheet[r][c + 4].value)
                        prom = name.replace(' ', '').lower()
                        modul_cards.append({
                            'id': modul_id,
                            'prom':prom,
                            'name': name
                        })

                        product_cards.append({
                            'modul_id': modul_id,
                            'id': prod_id,
                            'prom':prom,
                            'name': name,
                            'w': '',
                            'des': '',
                            'price': price
                        })

                        modul_id += 1
                        prod_id += 1


                    except:
                        logger.debug('Список передпокоїв закінчився на рядку %s', r, exc_info=True)
                        break

    logger.info('Читаємо модульні передпокої')
    for r in range(sheet.max_row):
        r += 1
        for c in range(sheet.max_column):
            cell = str(sheet[r][c].value)
            match = re.search("прихожа", cell)
            
            if match:
                
                modul_id += 1
                prod_id += 1

                name = cell[7:]
                
                logger.info('Знайдено серію: %s (рядок %s)', name, r)
                
                column = c + 4
                row = r
                prom = name.replace(' ', '').lower()

                modul_cards.append({
                    'id': modul_id,
                    'prom':prom,
                    'name': name
                })

                product_cards.append({
                    'modul_id': modul_id,
                    'id': prod_id,
                    'prom':prom,
                    'name': name,
                    'w': '',
                    'des': '',
                    'price': 0
                })


                while True:
                    row += 1
                    try:
                        name = str(sheet[row][c].value)
                        price = int(sheet[row][column].value)
                        prod_id += 1
                        prom = name.replace(' ', '').lower()

                        product_cards.append({
                            'modul_id': modul_id,
                            'id': prod_id,
                            'prom':prom,
                            'name': name,
                            'w': '',
                            'des': '',
                            'price': price
                        })
                        

                    except:
                        logger.debug('Список модулів закінчився на рядку %s', row, exc_info=True)
                        break
            else:
                pass
    logger.info('Читаємо передпокої "Рене"')
    for r in range(sheet.max_row):
        r += 1
        for c in range(sheet.max_column):
            cell = str(sheet[r][c].value)
            match = re.search("тумба під взуття", cell)
            
            if match:
                
                modul_id += 1
                prod_id += 1

                name = cell
                
                logger.info('Знайдено серію: %s (рядок %s, modul_id=%s)', name, r, modul_id)
                
                column = c + 4
                row = r
                prom = name.replace(' ', '').lower()

                modul_cards.append({
                    'id': modul_id,
                    'prom':prom,
                    'name': name
                })

                product_cards.append({
                    'modul_id': modul_id,
                    'id': prod_id,
                    'prom':prom,
                    'name': name,
                    'w': '',
                    'des': '',
                    'price': 0
                })


                while True:
                    row += 1
                    try:
                        name = str(sheet[row][c].value)
                        price = int(sheet[row][column].value)
                        prod_id += 1
                        prom = name.replace(' ', '').lower()

                        product_cards.append({
                            'modul_id': modul_id,
                            'id': prod_id,
                            'prom':prom,
                            'name': name,
                            'w': '',
                            'des': '',
                            'price': price
                        })
                    
                    except:
                        logger.debug('Список модулів закінчився на рядку %s', row, exc_info=True)
                        break
            else:
                pass


    logger.info('Зчитано з файлу: серій %s, товарів %s', len(modul_cards), len(product_cards))

    if not modul_cards:
        logger.warning('У файлі не знайдено жодного передпокою')

    #Оновлення товара
    stock = []

    for m in modul_cards:
        manufacturer = 2
        external_category = 'get_peredpokoi_products_svitmebliv'
        category = Category.objects.get(id=6)
        
        seria = Seria.objects.filter(external_id = m['prom'], manufacturer_id = manufacturer)

        if seria.exists():
            #Оновлюємо
            seria = seria.first()
            logger.info('Серія вже існує: %s (id=%s)', seria.name, seria.id)

            

        else:
            #Додаємо
            seria = Seria(
                name=m['name'],
                external_id=m['prom'],
                manufacturer_id=manufacturer
            )
            seria.save()
            logger.info('Додано серію: %s (id=%s)', seria.name, seria.id)

            

        for p in product_cards:
                if p['modul_id'] == m['id']:

                    change_category_modul(manufacturer, 'modul', p['prom'], external_category, seria)

                    product = Product.objects.filter(external_id = p['prom'],\
                        seria = seria, manufacturer_id = manufacturer,\
                            external_category = external_category)

                    
                    if product.exists():
                        #Оновлюємо
                        product = product.first()
                        price = ProductPrice.objects.filter(product = product)

                        if price.exists():
                            price = price.first()

                            price.price = p['price']
                            price.save()

                        else:
                            logger.warning('У товару немає ціни в базі, ціну %s не записано: %s (id=%s)', p['price'], product.name, product.id)

                        logger.info('Оновлено товар: %s (id=%s)', product.name, product.id)

                        

                        stock.append(product.id)

                    else:
                        #Додаємо

                        product = Product(
                            seria=seria,
                            external_id=p['prom'],
                            manufacturer_id=manufacturer,
                            external_seria=m['prom'],
                            external_category=external_category,
                            name=p['name'],
                        )
                        product.save()
                        

                        price = ProductPrice(
                            product=product,
                            is_main=True,
                            price=p['price'],
                        )
                        price.save()
                        
                        product.category.add(category)

                        logger.info('Додано товар: %s (id=%s)', product.name, product.id)

                        

                        stock.append(product.id)


        logger.info('-'*50)

    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)

    for product in products:

        if product.id not in stock:
            product.delete()

            

            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)

    
    deleted_series = Seria.objects.filter(products__isnull=True).delete()
    logger.info('Видалено порожні серії: %s', deleted_series[1])

    logger.info('get_peredpokoi_products_svitmebliv: імпорт завершено, актуальних товарів: %s', len(stock))


def get_peredpokoi_products_comfortmebli():
    logger.info('get_peredpokoi_products_comfortmebli: початок імпорту')
    path = File.objects.get(id=32).files
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[0]
    
    modul_cards = []
    product_cards = []
    img_cards = []
    modul_id = 0
    prod_id = 0

    for r in range(sheet.max_row):
        r += 1
        cell = str(sheet[r][1].value)

        if r != 1:

            prod_id += 1
            modul_id += 1

            prom = str(sheet[r][0].value)
            name = str(sheet[r][1].value)
            price = str(sheet[r][2].value)

            width = str(sheet[r][5].value)

            img_list =str(sheet[r][14].value).split(';')
            img_list.insert(0, str(sheet[r][13].value)) 

            des = str(sheet[r][15].value)


            product_cards.append({
                'modul_id':modul_id,
                'prom':prom, 
                'id': prod_id,
                'name': name,
                'width':width,
                'des': des,
                'price':price
            })

            modul_cards.append({
                'prom':prom,
                'id':modul_id,
                'name':name,
            })

            logger.info('Зчитано товар: %s, ціна %s (external_id=%s)', name, price, prom)

            for img in img_list:
                try:
                    img_name = img.split('/')[len(img.split('/')) - 1]
                    img_cards.append({
                        'id': prod_id,
                        'img': img_name,
                        'url': img
                    })

                except Exception as ex:
                    logger.warning('Не вдалося обробити посилання на зображення: %s', img, exc_info=True)



    #Оновлення товара
    stock = []

    logger.info('Зчитано: серій %s, товарів %s', len(modul_cards), len(product_cards))
    for m in modul_cards:
        manufacturer = 1
        external_category = 'get_peredpokoi_products_comfortmebli'
        category = Category.objects.get(id=6)
        
        seria = Seria.objects.filter(external_id = m['prom'], manufacturer_id = manufacturer)

        if seria.exists():
            #Оновлюємо
            seria = seria.first()
            logger.info('Серія вже існує: %s (id=%s)', seria.name, seria.id)

            

        else:
            #Додаємо
            seria = Seria(
                name=m['name'],
                external_id=m['prom'],
                manufacturer_id=manufacturer
            )
            seria.save()
            logger.info('Додано серію: %s (id=%s)', m['name'], seria.id)

            

        for p in product_cards:
                if p['modul_id'] == m['id']:
                    
                    change_category_modul(manufacturer, 'modul', p['prom'], external_category, seria)

                    product = Product.objects.filter(external_id = p['prom'],\
                        seria = seria, manufacturer_id = manufacturer,\
                            external_category = external_category)

                    
                    if product.exists():
                        #Оновлюємо
                        product = product.first()
                        price = ProductPrice.objects.filter(product = product)

                        if price.exists():
                            price = price.first()

                            price.price = p['price']
                            price.save()

                        logger.info('Оновлено товар: %s (id=%s)', product.name, product.id)

                        

                        stock.append(product.id)

                    else:
                        #Додаємо

                        product = Product(
                            published=True,
                            seria=seria,
                            external_id=p['prom'],
                            manufacturer_id=manufacturer,
                            external_seria=m['prom'],
                            external_category=external_category,
                            name=p['name'],
                            description=p['des']
                        )

                        product.save()
                        

                        price = ProductPrice(
                            product=product,
                            is_main=True,
                            price=p['price'],
                            width=p['width'],
                        )

                        price.save()
                        main_img = True

                        for i in img_cards:
                            if i['id'] == p['id']:
                                logger.debug('Завантажуємо зображення: %s', i['url'])
                                try:
                                    img_bytes = requests.get(i['url'], headers=HEADERS).content
                                    with open(product_images_path + i['img'], "wb") as f:
                                        f.write(img_bytes)

                                    images_product = ProductImage.objects.create(
                                        product=product,
                                        image=str(i['img']),
                                        is_main=main_img
                                    )
                                except Exception as ex:
                                    logger.warning('Не вдалося завантажити зображення, зберігаємо посилання: %s', i['url'], exc_info=True)
                                    images_product = ProductImage.objects.create(
                                        product=product,
                                        image=str(i['url']),
                                        is_main=main_img
                                    )

                                main_img = False
                                images_product.save()


                        
                        product.category.add(category)

                        logger.info('Додано товар: %s (id=%s)', p['name'], product.id)

                        

                        stock.append(product.id)



    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)

    for product in products:

        if product.id not in stock:
            product.delete()

            

            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)

    
    logger.info('Видаляємо порожні серії')
    Seria.objects.filter(products__isnull=True).delete()

    logger.info('get_peredpokoi_products_comfortmebli: імпорт завершено, актуальних товарів: %s', len(stock))