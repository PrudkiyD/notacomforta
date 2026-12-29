from catalog.models import Product, ProductImage, ProductPrice, Category, Subcategory
from .Tools import HEADERS, change_category, change_category_modul, file_path, product_images_path, num_check
import xml.etree.ElementTree as ET
from update.models import File
from bs4 import BeautifulSoup
import requests
import time
import re
import openpyxl
import logging

logger = logging.getLogger(__name__)

def get_komody_tumby_matrolux():
    logger.info('get_komody_tumby_matrolux: початок імпорту')
    img_cards = []
    cards = []
    size_cards = []

    logger.info('Завантажуємо фід')
    req = requests.get(File.objects.get(id=4).url, headers=HEADERS)  
    src = req.text
    logger.info('Фід отримано: статус %s, %s символів', req.status_code, len(src))
    soup = BeautifulSoup(src, 'xml')
    item = soup.find_all('entry')

    for i in item:
        try: 
            title = i.find('title').get_text() if i.find('title') else None
            product_type = i.find('product_type').get_text() if i.find('product_type') else None
            product_id = i.find('id').get_text() if i.find('id') else None
            price = str(i.find('price').get_text()).replace('.00 UAH', '') if i.find('price') else None
            description = str(i.find('description').get_text()).replace('характеристики новых шкафов: ', '') if i.find('description') else ' '
            additional_image_link = i.find('additional_image_link').get_text() if i.find('additional_image_link') else None
            image_link = i.find('image_link').get_text() if i.find('image_link') else None
            img_list = [additional_image_link, image_link]

            sale = False
            old_price = None

            if i.find('sale_price'):
                old_price = price
                sale = True
                price = str(i.find('sale_price').get_text()).replace('.00 UAH', '') if i.find('sale_price') else None
            
            
            
            if  product_type == "Корпусні меблі":
                if len(str(product_id).split('-')) == 1:
                
                    update = False
                    subcategory = []

                    for cat_num in range(50):
                        if cat_num == 0:
                            cat = i.find(f'category').get_text() if i.find(f'category') else None
                        
                        else:
                            cat = i.find(f'category{cat_num}').get_text() if i.find(f'category{cat_num}') else None


                        if cat == 'Комоди':
                            update = True
                            subcategory.append(22)


                        if cat == 'Тумби':
                            update = True
                            subcategory.append(22) 


                        if cat == 'Під телевізор':
                            update = True
                            subcategory.append(27)


                        if cat == 'Тумби для взуття':
                            update = True
                            subcategory.append(24) 


                        if cat == 'Приліжкові тумби':
                            update = True
                            subcategory.append(25)


                    if update:

                        logger.info('Зчитано товар: %s', title)

                        cards.append({
                            'prom':product_id,
                            'id': product_id,
                            'name': title,
                            'des':description,
                            'subcategory':subcategory,
                            
                        })

                        size_cards.append(
                            {
                                'id': product_id,
                                'old_price':old_price,
                                'price':price,
                                'sale':sale,
                            }
                        )

                        
                        for img in img_list:
                            try:
                                img_name = img.split('/')[len(img.split('/')) - 1]
                                img_cards.append({
                                    'id': product_id,
                                    'img': img_name,
                                    'url': img
                                })

                                

                            except Exception as ex:
                                logger.warning('Не вдалося обробити посилання на зображення: %s', img, exc_info=True)
                        

                    

        except Exception as ex:
            logger.warning('Помилка при читанні товару з фіда (id=%s)', i.get('id'), exc_info=True)

    
    
    #Додаємо записи в базу
    stock = []

    logger.info('Зчитано: товарів %s, цін %s', len(cards), len(size_cards))
    for item in cards:
        category = Category.objects.get(id=11)
        manufacturer = 3
        external_category = 'get_komody_tumby_matrolux'

        change_category(manufacturer, 'komodytumby', item['prom'], external_category)

        try:
        #Оновлюємо ціну
            product = Product.objects.filter(
                external_id=item['prom'],
                manufacturer_id=manufacturer,
                external_category=external_category
            )

            if product.exists():
                price = ProductPrice.objects.filter(product=product.first())
                index = 0

                

                for s in size_cards:
                    if s['id'] == item['id']:
                        curent_price = price[index]

                        curent_price.price = s['price']
                        curent_price.old_price = s['old_price']
                        curent_price.sale = s['sale']
                        curent_price.save()

                        index += 1

                logger.info('Оновлено товар: %s (external_id=%s)', product[0].name, item['prom'])

                

                stock.append(product[0].id)

            #Додаємо новий товар
            else:
                product = Product.objects.create(
                    published=True,  
                    external_id=item['prom'],  
                    external_category=external_category,
                    manufacturer_id=manufacturer,  
                    name=item['name'],  
                    description=item['des'],
                )

                product.category.add(category)

                for sub in item['subcategory']:
                    subcategory = Subcategory.objects.get(id=sub)
                    product.subcategory.add(subcategory)

                product.save()

                main_price = True

                for s in size_cards:
                    if s['id'] == item['id']:

                        prace_product = ProductPrice.objects.create(
                            product=product,
                            price=s['price'],
                            old_price=s['old_price'],
                            is_main=main_price,
                            sale=s['sale']
                        )

                        prace_product.save()
                        
                        main_price = False

                main_img = True

                for i in img_cards:
                    if i['id'] == item['id']:
                        try:
                            img_bytes = requests.get(i['url'], headers=HEADERS).content
                            with open(product_images_path + i['img'], "wb") as f:
                                f.write(img_bytes)

                            images_product = ProductImage.objects.create(
                                product=product,
                                image=str(i['img']),
                                is_main=main_img
                            )
                            logger.debug('Завантажено зображення: %s', i['url'])
                        except:
                            logger.warning('Не вдалося завантажити зображення, зберігаємо посилання: %s', i['url'], exc_info=True)
                            images_product = ProductImage.objects.create(
                                product=product,
                                image=str(i['url']),
                                is_main=main_img
                            )

                        main_img = False
                        images_product.save()

                

                logger.info('Додано товар: %s (id=%s)', item['name'], product.id)

                

                stock.append(product.id)

        except Exception as ex:
            
            logger.exception('Помилка при обробці товару: %s (external_id=%s)', item.get('name'), item.get('prom'))

    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)

    for product in products:

        if product.id not in stock:
            product.delete()

            

            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)

    logger.info('get_komody_tumby_matrolux: імпорт завершено, актуальних товарів: %s', len(stock))


def get_komody_tumby_everest():
    
    logger.info('get_komody_tumby_everest: початок імпорту')
    source = requests.get('https://everestm.com.ua/vse-komodi-i-tumbi/',headers=HEADERS).text
    soup = BeautifulSoup(source, 'html.parser')
    item = soup.find('ul', class_='pagination').find_all('a')
    pag_list = ['https://everestm.com.ua/vse-komodi-i-tumbi/', ]

    cards = []
    img_cards = []
    color_cards = []
    link_list = []
    prod_id = 0

    # Забераємо пагенацію

    for i in item:
        if i.get('href') not in pag_list:
            logger.info('Знайдено сторінку: %s', i.get('href'))
            pag_list.append(i.get('href'))
    time.sleep(2)

    # Забераємо посилання на товар

    for url in pag_list:
        source = requests.get(url,headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')
        item = soup.find('div', class_='products-block').find_all('a', class_='product-name')
        for i in item:
            if i.get('href') not in link_list:
                link_list.append(i.get('href'))
                logger.info('Знайдено посилання на товар №%s: %s', len(link_list), i.get('href'))

        time.sleep(2)

    # Забераємо інформацію про товар

    for i in link_list:
        source = requests.get(i,headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')

        name = soup.find('h1').get_text()
        desc_text = soup.find('div', class_='nav-desc').get_text()
        char = soup.find('div', class_='nav-characteristic').get_text()
        prop_list = soup.find('div', class_='portrait').find('div', class_='col-sm-6').find_all('tr')
        size = ['', '', '']
        prom = i

        desc_text = desc_text + char

        try:
            price = soup.find('span', class_='autocalc-product-special').get_text()

        except:
            logger.debug('Акційну ціну не знайдено, беремо звичайну', exc_info=True)
            price = soup.find('span', class_='autocalc-product-price').get_text()


        logger.info('Назва товару: %s', name)
        logger.debug('Ціна: %s', price)

        for i in prop_list:
            val = i.get_text()

            w_match = re.search('Ширина', val)
            h_match = re.search('Висота', val)
            d_match = re.search('Глибина', val)

            if w_match:
                size[0] = num_check(val)

            if h_match:
                size[1] = num_check(val)

            if d_match:
                size[2] = num_check(val)
        

        cards.append({
            'id': prod_id,
            'prom': prom,
            'name': name,
            'des': desc_text,
            'w': size[0],
            'h': size[1],
            'd': size[2],
            'price': price,
        })

        try:
            img = soup.find('a', class_='thumbnail').get('href')
            logger.debug('Зображення: %s', img)
            img_name = img.split('/')[len(img.split('/')) - 1]
            img_bytes = requests.get(img).content
            with open("/home/ay507291/notacomforta.pl.ua/www/media/" + img_name.replace('%', ''), "wb") as f:
                f.write(img_bytes)

            img_cards.append({
                'id': prod_id,
                'img': img_name.replace('%', '')
            })
        except:
            logger.debug('Не вдалося прочитати зображення товару', exc_info=True)
            pass

        prod_id += 1

        time.sleep(1)

    logger.info('get_komody_tumby_everest: читання завершено, запис у базу не виконується')

    #Оновлюємо наявність


def get_komody_tumby_arbordrev():

    logger.info('get_komody_tumby_arbordrev: початок імпорту')
    pag_list = ['https://arbordrev.com.ua/tumbikomodi', ]
    links_list = []

    cards = []
    img_cards = []
    color_cards = []
    link_list = []
    prod_id = 0
    size = ['', '', '']

    # Забераємо пагенацію

    for num in range(100):
        try:
            source = requests.get(pag_list[num],headers=HEADERS).text
            soup = BeautifulSoup(source, 'html.parser')
            pagination = soup.find('div', class_='wd-loop-footer products-footer').find('a').get('href')

            if pagination not in pag_list:
                pag_list.append(pagination)

        except:
            logger.debug('Збір пагінації завершено на сторінці %s', num, exc_info=True)
            break

    # Забераємо посилання на товар

    for url in pag_list:
        source = requests.get(url,headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')
        links = soup.find_all('h3', class_='wd-entities-title')

        for i in links:
            link = i.find('a').get('href')
            if link not in links_list:
                links_list.append({
                    'num': len(links_list),
                    'url': link
                })
                logger.info('Знайдено посилання на товар №%s: %s', len(links_list), link)

        time.sleep(1)

    # Забераємо інформацію про товар

    for url in links_list:
        source = requests.get(url['url'],headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')
        name = soup.find('h1').get_text()
        price = soup.find('div', class_='col-lg-6 col-12 col-md-6 wd-price-outside summary entry-summary').find('bdi').getText()
        desc_text = soup.find('div', class_='wc-tab-inner').get_text()
        chek_list = soup.find('table', class_='variations').find('tbody').find_all('tr')
        img_list = soup.find('div', class_='product-image-wrap').find('a').get('href')
        prop_list = soup.find('div', class_='woocommerce-Tabs-panel woocommerce-Tabs-panel--additional_information panel entry-content wc-tab').find_all('tr')
        list = []
        material = []

        logger.info('Зчитано товар №%s: %s, ціна %s', url['num'], name, price)
        
        img_cards.append({
            'id': url['num'],
            'img': img_list
        })


        for i in chek_list:
            text = i.find('label').get_text()
            chek = re.search('Колір', text)

            if chek:
                arria = i.find_all('li')

                for a in arria:
                    color = a.find('img').get('src')
                    color_cards.append({
                        'id': url['num'],
                        'img': color
                    })

        for i in chek_list:
            text = i.find('label').get_text()
            chek = re.search('Порода дерева', text)

            if chek:
                arria = i.find_all('li')

                for a in arria:
                    active = a.get('aria-checked')

                    if active == 'true':
                        material.append(a.get_text())


        for i in chek_list:
            text = i.find('label').get_text()
            chek = re.search('Порода дерева', text)

            if chek:
                arria = i.find_all('li')

                for a in arria:
                    active = a.get_text()

                    if active not in material:
                        material.append(active)

        logger.debug('Матеріали: %s', material)

        for i in prop_list:
            val = i.get_text()

            w_match = re.search('Ширина', val)
            h_match = re.search('Висота', val)
            d_match = re.search('Глибина', val)

            if w_match:
                size[0] = num_check(val)

            if h_match:
                size[1] = num_check(val)

            if d_match:
                size[2] = num_check(val)

        logger.debug('Розмір: %s', size)

        cards.append({
            'id': url['num'],
            'name': name,
            'des': desc_text,
            'w': size[0],
            'h': size[1],
            'd': size[2],
            'price': price,
        })

    logger.info('get_komody_tumby_arbordrev: читання завершено, запис у базу не виконується')

    #Оновлюємо ціни


def get_komody_tumby_lion():
    logger.info('get_komody_tumby_lion: початок імпорту')
    path ="/home/ay507291/notacomforta.pl.ua/www"+File.objects.get(id=7).file_up.url
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[2]
    cards = []
    prod_id = 0

    for r in range(sheet.max_row):
        r += 1
        cell = sheet[r][1].value

        match = re.search('Комоди,   направляючі телескопічні ', str(cell))

        if match:
            r = r + 2
            while True:
                r += 1
                cell = sheet[r][1].value

                if cell:
                    name = str(sheet[r][1].value)
                    price = round(int(sheet[r][5].value))
                    size = str(sheet[r][4].value)
                    size = size.split('х')

                    cards.append({
                        'id': prod_id,
                        'name': name,
                        'des': '',
                        'w': size[0],
                        'h': size[2],
                        'd': size[1],
                        'price': price,
                    })

                    logger.info('Зчитано товар №%s: %s, ціна %s, розмір %s', prod_id, name, price, size)
                    prod_id += 1

                else:
                    break


    for r in range(sheet.max_row):
        r += 1
        cell = sheet[r][1].value

        
        match = re.search('Тумби до ліжок,   направляючі телескопічні ', str(cell))

        if match:
            r = r + 2
            while True:
                r += 1
                cell = sheet[r][1].value

                if cell == "Офісні меблі, столи геймерські, комп'ютерні":
                    break

                else:
                    name = str(sheet[r][1].value)
                    price = round(int(sheet[r][5].value))
                    size = str(sheet[r][4].value)
                    size = size.split('х')

                    cards.append({
                        'id': prod_id,
                        'name': name,
                        'des': '',
                        'w': size[0],
                        'h': size[2],
                        'd': size[1],
                        'price': price,
                    })

                    logger.info('Зчитано товар №%s: %s, ціна %s, розмір %s', prod_id, name, price, size)
                    prod_id += 1

    logger.info('get_komody_tumby_lion: читання завершено, запис у базу не виконується')

    #Оновлюємо ціни


def get_komody_tumby_svitmebliv():
    logger.info('get_komody_tumby_svitmebliv: початок імпорту')
    path =File.objects.get(id=13).files
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[2]

    cards = []
    size_cards = []
    prod_id = 0

    for c in range(sheet.max_column):
        for r in range(sheet.max_row):
            r += 1
            cell = sheet[r][c].value
            match = re.search('комоди', str(cell))

            if match:
                logger.info('Знайдено розділ: %s (аркуш "%s", рядок %s)', cell, sheet.title, r)

                while True:
                    r += 1
                    name = str(sheet[r][6].value)
                    price = str(sheet[r][10].value)
                    match = re.search('комод', name)

                    if match:
                        cards.append({
                            'prom': name,
                            'id': prod_id,
                            'name': name,
                            
                        })

                        size_cards.append({
                            'id': prod_id,
                            'price': price,
                        })

                        logger.info('Зчитано товар: %s, ціна %s (рядок %s)', name, price, r)
                        prod_id += 1

                    else:
                        logger.debug('Список товарів закінчився на рядку %s', r)
                        break
    
    for c in range(sheet.max_column):
        for r in range(sheet.max_row):
            r += 1
            cell = sheet[r][c].value
            match = re.search('Приліжкові тумби', str(cell))

            if match:
                logger.info('Знайдено розділ: %s (аркуш "%s", рядок %s)', cell, sheet.title, r)

                while True:
                    r += 1
                    name = str(sheet[r][6].value)
                    price = str(sheet[r][10].value)
                    match = re.search('спальня', name)

                    if match:
                        logger.debug('Список товарів закінчився на рядку %s', r)
                        break
                        

                    else:
                        cards.append({
                            'prom': name,
                            'id': prod_id,
                            'name': name,
                            
                        })

                        size_cards.append({
                            'id': prod_id,
                            'price': price,
                        })

                        logger.info('Зчитано товар: %s, ціна %s (рядок %s)', name, price, r)
                        prod_id += 1

    sheet = book.worksheets[0]
    for c in range(sheet.max_column):
        for r in range(sheet.max_row):
            r += 1
            cell = sheet[r][c].value
            match = re.search('ТВ - Тумби', str(cell))

            if match:
                logger.info('Знайдено розділ: %s (аркуш "%s", рядок %s)', cell, sheet.title, r)

                while True:
                    try:
                        r += 1
                        name = str(sheet[r][0].value)
                        price = int(sheet[r][4].value)

                        cards.append({
                            'prom': name,
                            'id': prod_id,
                            'name': name,
                            
                        })

                        size_cards.append({
                            'id': prod_id,
                            'price': price,
                        })

                        logger.info('Зчитано товар: %s, ціна %s (рядок %s)', name, price, r)
                        prod_id += 1

                    except:
                        logger.debug('Список товарів закінчився на рядку %s', r, exc_info=True)
                        break

    
    logger.info('Зчитано з файлу: товарів %s, цін %s', len(cards), len(size_cards))

    if not cards:
        logger.warning('У файлі не знайдено жодного комода чи тумби')

    #Додаємо записи в базу
    stock = []

    for item in cards:
        category = Category.objects.get(id=11)
        manufacturer = 2
        external_category = 'get_komody_tumby_svitmebliv'

        change_category(manufacturer, 'komodytumby', item['prom'], external_category)

        try:
        #Оновлюємо ціну
            product = Product.objects.filter(
                external_id=item['prom'],
                manufacturer_id=manufacturer,
                external_category=external_category
            )

            if product.exists():
                price = ProductPrice.objects.filter(product=product.first())
                index = 0

                

                for s in size_cards:
                    if s['id'] == item['id']:
                        curent_price = price[index]
                        curent_price.price = s['price']
                        curent_price.save()

                        index += 1

                logger.info('Оновлено товар: %s (external_id=%s)', product[0].name, item['prom'])

                

                stock.append(product[0].id)

            #Додаємо новий товар
            else:
                product = Product.objects.create(  
                    external_id=item['prom'],  
                    external_category=external_category,
                    manufacturer_id=manufacturer,  
                    name=item['name'],
                )

                product.category.add(category)

                product.save()

                main_price = True

                for s in size_cards:
                    if s['id'] == item['id']:

                        prace_product = ProductPrice.objects.create(
                            product=product,
                            price=s['price'],
                            is_main=main_price,
                        )

                        prace_product.save()
                        main_price = False

                logger.info('Додано товар: %s (id=%s)', product.name, product.id)

                

                stock.append(product.id)

        except Exception as ex:
            
            logger.exception('Помилка при обробці товару: %s (external_id=%s)', item['name'], item['prom'])

    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)

    for product in products:

        if product.id not in stock:
            product.delete()

            

            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)

    logger.info('get_komody_tumby_svitmebliv: імпорт завершено, актуальних товарів: %s', len(stock))    


def get_komody_tumby_olimp():
    logger.info('get_komody_tumby_olimp: початок імпорту')
    path ="/home/ay507291/notacomforta.pl.ua/www"+File.objects.get(id=8).file_up.url
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[0]
    prod_id = 0
    cards = []

    for r in range(sheet.max_row):

        r += 1
        cell = str(sheet[r][0].value)
        match = re.search('Тумби і комоди', cell)

        if match:

            while True:
                r += 1

                name = str(sheet[r][0].value)
                match = re.search('Столи та столики', name)


                if match:
                    break

                else:
                    try:

                        price = round(int(sheet[r][3].value) * 1.4)

                        cards.append({
                            'id': prod_id,
                            'name': name,
                            'des': '',
                            'w': '',
                            'h': '',
                            'd': '',
                            'price': price,
                        })

                        logger.info('Зчитано товар №%s: %s, ціна %s', prod_id, name, price)
                        prod_id += 1

                    except:
                        logger.debug('Рядок %s пропущено', r, exc_info=True)
                        pass

    logger.info('get_komody_tumby_olimp: читання завершено, запис у базу не виконується')

    #Оновлюємо ціни


def get_komody_tumby_kompanit():
    logger.info('get_komody_tumby_kompanit: початок імпорту')
    type_link = ['https://kompanit.com.ua/catalog/tumbi-pid-vzuttya/c24',
                 'https://kompanit.com.ua/catalog/tumbi-pid-tv/c1',
                 'https://kompanit.com.ua/catalog/tumbi-prilizhkovi/c18',
                 'https://kompanit.com.ua/catalog/komodi/c5',
                 'https://kompanit.com.ua/catalog/tryumo/c23'
                 ]

    pag_list = []
    prod_link = []
    cards = []
    size_cards = []
    img_cards = []


    for i in type_link:
        source = requests.get(i,headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')

        pag_list.append(i)
        pagination = soup.find_all('a', class_='pagination__number')

        # Забераємо пагенацію

        for p in pagination:
            pag = p.get('href')
            if pag not in pag_list and pag:
                pag_list.append(pag)
        time.sleep(1)

    # Забераємо посилання на товар

    for url in pag_list:
        source = requests.get(url,headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')

        links = soup.find_all('div', class_='gcell gcell--12 gcell--xs-6 gcell--md-4')

        for l in links:
            link = l.find('a').get('href')

            if link not in prod_link:
                prod_link.append({
                    'num': len(prod_link),
                    'url': link
                })

        time.sleep(1)

    # Забераємо інформацію про товар

    for url in prod_link:
        source = requests.get(url=url['url'],headers=HEADERS).text
        soup = BeautifulSoup(source, 'html.parser')

        name = soup.find('h1').get_text()
        color_desc = soup.find('div', class_='item-colors')
        desc_text = soup.find('div', class_='tabs _mb-sm').get_text()
        prop_list = soup.find('div', class_='tabs _mb-sm').find_all('li')
        size = ['', '', '']



        logger.info('Читаємо товар: %s', url['url'])
        logger.info('Назва товару: %s', name)

        for i in prop_list:
            val = i.get_text()

            w_match = re.search('Ширина', val)
            h_match = re.search('Висота', val)
            d_match = re.search('Глибина', val)

            if w_match:
                size[0] = num_check(val)

            if h_match:
                size[1] = num_check(val)

            if d_match:
                size[2] = num_check(val)

        cards.append({
            'id': url['num'],
            'prom': name,
            'name': name,
            'des': desc_text + str(color_desc),
        })

        size_cards.append(
                {
                    'id': url['num'],
                    'w': size[0],
                    'h': size[1],
                    'd': size[2],
                }
            )

        img_list = soup.find('div', class_='gcell gcell--12 gcell--def-6').find_all('a')

        for i in img_list:
            img = i.get('data-mfp-src')
            logger.debug('Зображення: %s', img)
            img_name = img.split('/')[len(img.split('/')) - 1]

            img_cards.append({
                'id': url['num'],
                'img': img_name,
                'url': img
            })
        
        logger.debug('Розмір: %s', size)



    #Додаємо записи в базу
    
    stock = []

    logger.info('Зчитано: товарів %s, цін %s', len(cards), len(size_cards))
    for item in cards:
        category = Category.objects.get(id=11)
        manufacturer = 19
        external_category = 'get_komody_tumby_kompanit'

        change_category(manufacturer, 'komodytumby', item['prom'], external_category)

        try:
        #Оновлюємо ціну
            product = Product.objects.filter(
                external_id=item['prom'],
                manufacturer_id=manufacturer,
                external_category=external_category
            )

            if product.exists():
                logger.info('Оновлено товар: %s (external_id=%s)', product[0].name, item['prom'])

                

                stock.append(product[0].id)

            #Додаємо новий товар
            else:
                product = Product.objects.create(
                    published=True,  
                    external_id=item['prom'],  
                    external_category=external_category,
                    manufacturer_id=manufacturer,  
                    name=item['name'],  
                    description=item['des'],
                )

                product.category.add(category)

                main_price = True

                for s in size_cards:
                    if s['id'] == item['id']:

                        prace_product = ProductPrice.objects.create(
                            product=product,
                            price=0,
                            width=s['w'],
                            height=s['h'],
                            depth=s['d'],
                            is_main=main_price,
                        )

                        prace_product.save()
                        
                        main_price = False

                main_img = True

                for i in img_cards:
                    if i['id'] == item['id']:
                        try:
                            img_bytes = requests.get(i['url'], headers=HEADERS).content
                            with open(product_images_path + i['img'], "wb") as f:
                                f.write(img_bytes)

                            images_product = ProductImage.objects.create(
                                product=product,
                                image=str(i['img']),
                                is_main=main_img
                            )
                        except:
                            logger.warning('Не вдалося завантажити зображення, зберігаємо посилання: %s', i['url'], exc_info=True)
                            images_product = ProductImage.objects.create(
                                product=product,
                                image=str(i['url']),
                                is_main=main_img
                            )

                        main_img = False
                        images_product.save()

                product.save()

                logger.info('Додано товар: %s (id=%s)', item['name'], product.id)

                

                stock.append(product.id)

        except Exception as ex:
            
            logger.exception('Помилка при обробці товару: %s (external_id=%s)', item.get('name'), item.get('prom'))

    
    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)

    for product in products:

        if product.id not in stock:
            product.delete()

            

            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)

    logger.info('get_komody_tumby_kompanit: імпорт завершено, актуальних товарів: %s', len(stock))


def get_komody_tumby_neman():
    logger.info('get_komody_tumby_neman: початок імпорту')
    path ="/home/ay507291/notacomforta.pl.ua/www"+File.objects.get(id=9).file_up.url
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet_1 = book.worksheets[0]

    prod_id = 0
    cards = []
    img_cards = []

    for r in range(sheet_1.max_row):
        r += 1

        cell = str(sheet_1[r][3].value)
        match = re.search('Комод', cell)
        match2 = re.search('Тумба', cell)

        if match or match2:
            prod_id += 1
            prom = str(sheet_1[r][0].value)
            name = str(sheet_1[r][3].value)
            des = str(sheet_1[r][37].value)
            name_ru = str(sheet_1[r][4].value)
            des_ru = str(sheet_1[r][38].value)
            price = str(sheet_1[r][9].value)[:-3]
            img_list = str(sheet_1[r][15].value).split(';')
            img_list = [line.rstrip() for line in img_list]

            cards.append({
                'id': prod_id,
                'prom':prom,
                'name': name,
                'name_ru': name_ru,
                'des': des,
                'des_ru': des_ru,
                'w': '',
                'h': '',
                'd': '',
                'price': price,
            })



            for i in img_list:
                try:
                    img = i
                    img_name = img.split('/')[len(img.split('/')) - 1]
                    img_name = str(img_name).replace('%', '')
                    img_bytes = requests.get(img).content
                    with open("/home/ay507291/notacomforta.pl.ua/www/media/" + img_name, "wb") as f:
                        f.write(img_bytes)

                    img_cards.append({
                        'id': prod_id,
                        'img': img_name
                    })
                except:
                    logger.debug('Не вдалося прочитати зображення товару', exc_info=True)
                    pass

            logger.debug('external_id: %s', prom)
            logger.info('Зчитано товар: %s, ціна %s', name, price)

    logger.info('get_komody_tumby_neman: читання завершено, запис у базу не виконується')

    #Оновлюємо ціни


def get_komody_tumby_comfortmebli():
    logger.info('get_komody_tumby_comfortmebli: початок імпорту')
    path =File.objects.get(id=35).files
    logger.info('Файл: %s', path)
    book = openpyxl.load_workbook(filename=path)
    sheet = book.worksheets[0]
    cards = []
    size_cards = []
    img_cards = []
    prod_id = 0

    for r in range(sheet.max_row):
        r += 1
        cell = str(sheet[r][1].value)

        if r != 1:

            prod_id += 1
            prom = str(sheet[r][0].value)
            name = str(sheet[r][1].value)
            price = str(sheet[r][2].value)

            img_list =str(sheet[r][18].value).split(';')
            img_list.insert(0, str(sheet[r][17].value)) 

            width = str(sheet[r][4].value)

            des = f"Ширина, мм: {str(sheet[r][4].value)}"


            cards.append({
                'prom':prom, 
                'id': prod_id,
                'name': name,
                'des': des,
            })

            size_cards.append({
                'id': prod_id,
                'price':price,
                'width':width,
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


    #Додаємо записи в базу
    stock = []

    logger.info('Зчитано: товарів %s, цін %s', len(cards), len(size_cards))
    for item in cards:
        category = Category.objects.get(id=11)
        manufacturer = 1
        external_category = 'get_komody_tumby_comfortmebli'

        change_category(manufacturer, 'komodytumby', item['prom'], external_category)

        try:
        #Оновлюємо ціну
            product = Product.objects.filter(
                external_id=item['prom'],
                manufacturer_id=manufacturer,
                external_category=external_category
            )

            if product.exists():
                price = ProductPrice.objects.filter(product=product.first())
                index = 0

                

                for s in size_cards:
                    if s['id'] == item['id']:
                        curent_price = price[index]
                        curent_price.price = s['price']
                        curent_price.save()

                        index += 1

                logger.info('Оновлено товар: %s (external_id=%s)', product[0].name, item['prom'])

                

                stock.append(product[0].id)

            #Додаємо новий товар
            else:
                product = Product.objects.create(
                    published=True,  
                    external_id=item['prom'],  
                    external_category=external_category,
                    manufacturer_id=manufacturer,  
                    name=item['name'],  
                    description=item['des'],
                )

                product.category.add(category)

                product.save()

                main_price = True

                for s in size_cards:
                    if s['id'] == item['id']:

                        prace_product = ProductPrice.objects.create(
                            product=product,
                            price=s['price'],
                            is_main=main_price,
                            width=s['width']
                        )

                        prace_product.save()
                        main_price = False

                main_img = True

                for i in img_cards:
                    if i['id'] == item['id']:
                        try:
                            img_bytes = requests.get(i['url'], headers=HEADERS).content
                            with open(product_images_path + i['img'], "wb") as f:
                                f.write(img_bytes)

                            images_product = ProductImage.objects.create(
                                product=product,
                                image=str(i['img']),
                                is_main=main_img
                            )
                            logger.debug('Завантажено зображення: %s', i['url'])
                        except:
                            logger.warning('Не вдалося завантажити зображення, зберігаємо посилання: %s', i['url'], exc_info=True)
                            images_product = ProductImage.objects.create(
                                product=product,
                                image=str(i['url']),
                                is_main=main_img
                            )

                        main_img = False
                        images_product.save()

                

                logger.info('Додано товар: %s (id=%s)', item['name'], product.id)

                

                stock.append(product.id)

        except Exception as ex:
            
            logger.exception('Помилка при обробці товару: %s (external_id=%s)', item.get('name'), item.get('prom'))

    #Видаляємо товар якого немає в наявності
    products = Product.objects.filter(external_category=external_category)

    for product in products:

        if product.id not in stock:
            product.delete()

            

            logger.info('Видалено товар: %s (external_id=%s)', product.name, product.external_id)

    logger.info('get_komody_tumby_comfortmebli: імпорт завершено, актуальних товарів: %s', len(stock))
    